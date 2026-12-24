"""Regression tests for host/session isolation and bounded lifecycle recovery."""
import concurrent.futures
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from framework.runtime.context import Context, context_from_event, discover_root
from framework.runtime.lifecycle import MAX_MESSAGE_CHARS, evaluate, handle
from framework.runtime.state import (DEFAULT_TTL, MissingSessionError, StateError,
                                     clear_session, load_state, session_path, update_state)


class SessionLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="clo lifecycle ")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        (self.root / "framework").mkdir()
        (self.root / "framework/manifest.json").write_text("{}")
        (self.root / "PROJECT.md").write_text("Project test")
        (self.root / "scripts").mkdir()
        (self.root / "quality_reports/plans").mkdir(parents=True)
        self.ctx = context_from_event({"cwd": str(self.root), "session_id": "task-a"}, "codex")

    def seed(self, ctx=None, now=None):
        ctx = ctx or self.ctx
        now = time.time() if now is None else now

        def mutate(state):
            state["guards"] = {"freeze": {"active": True, "allowed_paths": [str(self.root / "scripts")],
                                           "expires_at": now + DEFAULT_TTL}}

        return update_state(ctx, mutate, now=now)

    def cli(self, *args, session="task-a", host="codex", env=None, stdin=None):
        argv = [sys.executable, str(ROOT / "scripts/session_guards.py"), "--root", str(self.root), "--host", host]
        if session is not None:
            argv += ["--session", session]
        environment = dict(os.environ)
        environment.pop("CODEX_THREAD_ID", None)
        environment.update(env or {})
        return subprocess.run(argv + list(args), cwd=str(self.root), env=environment, input=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)

    def bind_entry(self, entry, ctx=None, *, path="SESSION_REPORT.md", dry_run=False):
        ctx = ctx or self.ctx
        options = ["--dry-run"] if dry_run else []
        result = self.cli("bind-checkpoint", path, "--entry-stdin", *options,
                          host=ctx.host, session=ctx.session_id, stdin=entry)
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(dry_run, report.get("dry_run", False))
        return report["checkpoint"]

    def restore(self, ctx=None, source="resume"):
        return handle({"hook_event_name": "SessionStart", "source": source}, ctx or self.ctx)

    def test_nested_root_discovery_and_explicit_root(self):
        nested = self.root / "scripts/nested"
        nested.mkdir()
        self.assertEqual(discover_root(nested), self.root)
        context = context_from_event({"cwd": str(nested), "session_id": "a"}, "claude", self.root)
        self.assertEqual(context.cwd, nested)
        with self.assertRaises(ValueError):
            context_from_event({"cwd": str(nested)}, "claude", nested)
        with self.assertRaises(ValueError):
            discover_root(self.root.parent)

    def test_sessions_and_hosts_have_separate_state(self):
        self.seed()
        other = Context(self.root, self.root, "codex", "task-b")
        claude = Context(self.root, self.root, "claude", "task-a")
        self.assertEqual(load_state(other), {})
        self.assertEqual(load_state(claude), {})
        self.assertNotEqual(session_path(other), session_path(self.ctx))
        self.assertNotEqual(session_path(claude), session_path(self.ctx))
        self.seed(other)
        clear_session(self.ctx)
        self.assertEqual(load_state(self.ctx), {})
        self.assertTrue(load_state(other)["guards"]["freeze"]["active"])

    def test_missing_session_never_uses_shared_default(self):
        ctx = context_from_event({"cwd": str(self.root)}, "claude")
        self.assertEqual(load_state(ctx), {})
        with self.assertRaises(MissingSessionError):
            update_state(ctx, lambda state: None)
        self.assertIn("no actual session ID", handle({"hook_event_name": "SessionStart"}, ctx))
        self.assertFalse((self.root / ".clo-author").exists())
        result = self.cli("careful", "on", session=None)
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / ".clo-author").exists())

    def test_environment_thread_identity_is_not_a_hook_session_fallback(self):
        result = self.cli("careful", "on", session=None, env={"CODEX_THREAD_ID": "child-thread"})
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse((self.root / ".clo-author").exists())
        result = self.cli("careful", "on", env={"CODEX_THREAD_ID": "child"})
        self.assertEqual(json.loads(result.stdout)["session_id"], "task-a")

    def test_hook_identity_message_does_not_invent_child_session_identity(self):
        message = handle({"hook_event_name": "SessionStart", "source": "startup"}, self.ctx)
        self.assertIn('"session_id": "task-a"', message)
        self.assertIn("hook-provided identity", message)
        self.assertIn("do not substitute a child thread ID", message)

    def test_valid_expiry_and_renewal_are_bounded(self):
        self.seed(now=100)
        self.assertTrue(load_state(self.ctx, now=101)["guards"])
        self.assertEqual(load_state(self.ctx, now=100 + DEFAULT_TTL), {})
        self.assertEqual(self.cli("careful", "on").returncode, 0)
        current = load_state(self.ctx)
        self.assertAlmostEqual(current["expires_at"], current["guards"]["careful"]["expires_at"], places=3)
        self.assertLessEqual(current["expires_at"], time.time() + DEFAULT_TTL)

    def test_invalid_expiry_and_guard_metadata_fail_closed(self):
        original = self.seed()
        path = session_path(self.ctx)
        for invalid in (None, "2026-09-08T12:00:00+02:00", float("nan"), True, time.time() + 2 * DEFAULT_TTL):
            candidate = dict(original, expires_at=invalid)
            path.write_text(json.dumps(candidate))
            with self.assertRaises(StateError):
                load_state(self.ctx)
        for mutate in (lambda value: value.update(expires_at=None),
                       lambda value: value.update(active="true"),
                       lambda value: value.update(allowed_paths=["scripts"]),
                       lambda value: value.update(allowed_paths=[])):
            candidate = json.loads(json.dumps(original))
            mutate(candidate["guards"]["freeze"])
            path.write_text(json.dumps(candidate))
            with self.assertRaises(StateError):
                load_state(self.ctx)

    def test_document_and_file_symlinks_are_rejected(self):
        target = self.root / "foreign"
        target.mkdir()
        (self.root / ".clo-author").symlink_to(target, target_is_directory=True)
        with self.assertRaises(StateError):
            self.seed()
        self.assertEqual(list(target.iterdir()), [])
        (self.root / ".clo-author").unlink()
        path = session_path(self.ctx, create=True)
        destination = target / "secret.json"
        destination.write_text("unchanged")
        path.symlink_to(destination)
        with self.assertRaises(StateError):
            self.seed()
        self.assertEqual(destination.read_text(), "unchanged")

    def test_state_identity_and_malformed_json_are_rejected(self):
        original = self.seed()
        path = session_path(self.ctx)
        for key, value in (("session_id", "other"), ("host", "claude"), ("root", "/another/project"), ("schema", 99)):
            path.write_text(json.dumps(dict(original, **{key: value})))
            with self.assertRaises(StateError):
                load_state(self.ctx)
        path.write_text("{")
        with self.assertRaises(StateError):
            load_state(self.ctx)
        self.assertIn("could not be accessed safely", handle({"hook_event_name": "PreCompact"}, self.ctx))

    def test_busy_lock_is_bounded_and_session_end_does_not_touch_other_state(self):
        self.seed()
        lock_path = session_path(self.ctx).with_suffix(".lock")
        with lock_path.open("r+") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            start = time.monotonic()
            message = handle({"hook_event_name": "SessionEnd"}, self.ctx)
            self.assertLess(time.monotonic() - start, 1.5)
            self.assertIn("could not be accessed safely", message)
        self.assertTrue(load_state(self.ctx)["guards"]["freeze"]["active"])

    def test_lock_symlink_rejected_and_lifecycle_is_advisory(self):
        path = session_path(self.ctx, create=True)
        target = self.root / "untouched"
        target.write_text("original")
        path.with_suffix(".lock").symlink_to(target)
        with self.assertRaises(OSError):
            self.seed()
        self.assertIn("could not be accessed safely", handle({"hook_event_name": "SessionStart"}, self.ctx))
        self.assertEqual(target.read_text(), "original")

    def test_independent_updates_preserve_guard_and_snapshot_fields(self):
        self.seed()
        update_state(self.ctx, lambda state: state.update(snapshot={"expires_at": time.time() + 100, "test": 1}))
        update_state(self.ctx, lambda state: state.update(bound_plan=str(self.root / "plan.md")))
        state = load_state(self.ctx)
        self.assertEqual(state["snapshot"]["test"], 1)
        self.assertTrue(state["guards"]["freeze"]["active"])

    def test_concurrent_updates_do_not_lose_writes(self):
        update_state(self.ctx, lambda state: state.update(count=0))

        def increment(_):
            def mutate(state):
                value = state["count"]
                time.sleep(0.005)
                state["count"] = value + 1
            # The API deliberately bounds each lock wait. Exercise lossless
            # updates without assuming every contender wins within 350 ms.
            deadline = time.monotonic() + 10
            while True:
                try:
                    update_state(self.ctx, mutate)
                    return
                except StateError as error:
                    if (str(error) != "Session state is busy; retry the requested operation"
                            or time.monotonic() >= deadline):
                        raise
                    time.sleep(0.01)

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(increment, range(12)))
        self.assertEqual(load_state(self.ctx)["count"], 12)

    def test_timed_out_update_does_not_mutate_state_and_can_be_retried(self):
        update_state(self.ctx, lambda state: state.update(count=0))
        path = session_path(self.ctx)
        before = path.read_bytes()
        calls = []

        def increment(state):
            calls.append(True)
            state["count"] += 1

        with path.with_suffix(".lock").open("r+") as held:
            fcntl.flock(held.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            start = time.monotonic()
            with self.assertRaisesRegex(StateError, "^Session state is busy; retry the requested operation$"):
                update_state(self.ctx, increment)
            self.assertLess(time.monotonic() - start, 1.5)
            self.assertEqual([], calls)
            self.assertEqual(before, path.read_bytes())

        update_state(self.ctx, increment)
        self.assertEqual([True], calls)
        self.assertEqual(1, load_state(self.ctx)["count"])

    def test_compaction_restores_only_bound_plan_with_source_not_type(self):
        plan = self.root / "quality_reports/plans/selected.md"
        plan.write_text("# SELECTED PLAN\nStatus: APPROVED\n- [ ] Selected work\n")
        unrelated = self.root / "quality_reports/plans/unrelated.md"
        unrelated.write_text("SECRET UNRELATED PLAN\n")
        log = self.root / "quality_reports/session_logs/latest.md"
        log.parent.mkdir()
        log.write_text("UNRELATED LOG\n")
        self.assertEqual(self.cli("bind-plan", str(plan)).returncode, 0)
        handle({"hook_event_name": "PreCompact", "trigger": "auto"}, self.ctx)
        startup = handle({"hook_event_name": "SessionStart", "type": "compact"}, self.ctx)
        self.assertNotIn("SELECTED PLAN", startup)
        for source in ("compact", "resume"):
            restored = handle({"hook_event_name": "SessionStart", "source": source}, self.ctx)
            self.assertIn("SELECTED PLAN", restored)
            self.assertNotIn("UNRELATED", restored)
        other = Context(self.root, self.root, "codex", "other")
        self.assertNotIn("SELECTED PLAN", handle({"hook_event_name": "SessionStart", "source": "resume"}, other))
        self.assertEqual(log.read_text(), "UNRELATED LOG\n")
        self.assertIn("snapshot", load_state(self.ctx))

    def test_no_plan_binding_does_not_search_project(self):
        (self.root / "quality_reports/plans/newest.md").write_text("UNRELATED ACTIVE PLAN")
        message = handle({"hook_event_name": "PreCompact"}, self.ctx)
        self.assertIn("no plan/checkpoint is bound", message)
        restored = handle({"hook_event_name": "SessionStart", "source": "compact"}, self.ctx)
        self.assertNotIn("UNRELATED", restored)

    def test_interleaved_report_entries_restore_the_right_bytes_for_each_session(self):
        log = self.root / "SESSION_REPORT.md"
        a = self.ctx
        b = Context(self.root, self.root, "codex", "task-b")
        other_host = Context(self.root, self.root, "claude", a.session_id)
        first = "## 2026-12-17 12:00 -- Credit\n贷款期限 A_ONLY\n"
        second = "## 2026-12-17 12:00 -- Credit\nPrêts en euros B_ONLY\n"
        prefix = "# Report\n## OLDEST\n" + "历史\n" * 1600
        log.write_text(prefix + first + second)
        # B appended before A could bind. A is neither the first nor the last entry.
        binding = self.bind_entry(first, a)
        self.assertEqual(str(log), binding["path"])
        self.assertEqual(len(prefix.encode()), binding["start_byte"])
        self.assertEqual(len((prefix + first).encode()), binding["end_byte"])
        self.assertEqual(hashlib.sha256(first.encode()).hexdigest(), binding["sha256"])
        self.assertNotIn("A_ONLY", session_path(a).read_text())
        self.bind_entry(second, b)
        with log.open("a") as output:
            output.write("## UNRELATED\n")
        for ctx, mine, theirs in ((a, first, "B_ONLY"), (b, second, "A_ONLY")):
            captured = evaluate({"hook_event_name": "PreCompact"}, ctx)
            self.assertEqual("snapshot_captured", captured.reason)
            self.assertNotIn(theirs, session_path(ctx).read_text())
            for source in ("compact", "resume"):
                restored = self.restore(ctx, source)
                self.assertIn(mine.strip(), restored)
                for forbidden in (theirs, "OLDEST", "UNRELATED"):
                    self.assertNotIn(forbidden, restored)
            self.assertNotIn(mine.strip(), self.restore(ctx, "startup"))
        self.assertNotIn("A_ONLY", self.restore(other_host))
        self.assertNotIn("B_ONLY", self.restore(other_host))

    def test_short_shared_log_rebind_unbind_and_expiry(self):
        ctx = Context(self.root, self.root, "claude", "task-a")
        log = self.root / "SESSION_REPORT.md"
        early, late = "## EARLY\n", "## LATE\n"
        log.write_text(early + "## OTHER\n")
        self.bind_entry(early, ctx)
        handle({"hook_event_name": "PreCompact"}, ctx)
        with log.open("a") as output:
            output.write(late)
        restored = self.restore(ctx)
        self.assertIn("EARLY", restored)
        self.assertNotIn("OTHER", restored)
        self.assertNotIn("LATE", restored)
        self.bind_entry(late, ctx)
        self.assertNotIn("snapshot", load_state(ctx))
        self.assertNotIn("EARLY", self.restore(ctx))
        handle({"hook_event_name": "PreCompact"}, ctx)
        restored = self.restore(ctx)
        self.assertIn("LATE", restored)
        self.assertNotIn("EARLY", restored)
        self.assertNotIn("OTHER", restored)
        self.assertEqual(0, self.cli("bind-checkpoint", "off", host=ctx.host).returncode)
        self.assertNotIn("checkpoint", load_state(ctx))
        self.assertNotIn("LATE", self.restore(ctx))
        self.bind_entry(late, ctx)
        handle({"hook_event_name": "PreCompact"}, ctx)
        update_state(ctx, lambda state: state.update(expires_at=time.time() - 1))
        self.assertNotIn("LATE", self.restore(ctx))
        self.assertNotIn("checkpoint", load_state(ctx))

    def test_unselected_shared_logs_and_pre_upgrade_snapshots_never_guess(self):
        for name in ("SESSION_REPORT.md", "quality_reports/research_journal.md"):
            log = self.root / name
            log.write_text("## FIRST_TASK\n## SECOND_TASK\n")
            result = self.cli("bind-checkpoint", name)
            self.assertEqual(2, result.returncode)
            self.assertIn("--entry-stdin", result.stderr)
            legacy = {"path": name, "excerpt": log.read_text()}
            update_state(self.ctx, lambda state: state.update(checkpoint=str(log), snapshot={
                "expires_at": time.time() + 60, "checkpoint": legacy}))
            before = self.restore()
            capture = evaluate({"hook_event_name": "PreCompact"}, self.ctx)
            self.assertEqual("document_unavailable", capture.reason)
            self.assertIn("unavailable", capture.message)
            for message in (before, self.restore()):
                self.assertIn("unavailable", message)
                self.assertNotIn("FIRST_TASK", message)
                self.assertNotIn("SECOND_TASK", message)

    def test_entry_binding_rejects_missing_ambiguous_and_invalid_input_without_rebinding(self):
        log = self.root / "SESSION_REPORT.md"
        good = "## GOOD\n"
        duplicate = "## DUPLICATE\n"
        log.write_text(good + duplicate * 2)
        self.bind_entry(good)
        handle({"hook_event_name": "PreCompact"}, self.ctx)
        before = session_path(self.ctx).read_bytes()
        for entry in ("", " \n", "## ABSENT\n", duplicate, "GOOD\n", "## GOO"):
            with self.subTest(entry=entry):
                failed = self.cli("bind-checkpoint", log.name, "--entry-stdin", stdin=entry)
                self.assertEqual(2, failed.returncode)
                self.assertNotIn("DUPLICATE", failed.stderr)
                self.assertEqual(before, session_path(self.ctx).read_bytes())
        self.assertIn("GOOD", self.restore())

    def test_entry_dry_run_writes_neither_state_nor_report(self):
        log = self.root / "SESSION_REPORT.md"
        entry = "## Preview 记录\n"
        log.write_text(entry)
        preview = self.bind_entry(entry, dry_run=True)
        self.assertFalse((self.root / ".clo-author").exists())
        self.assertEqual(preview, self.bind_entry(entry))
        before = session_path(self.ctx).read_bytes()
        result = self.cli("bind-checkpoint", "off", "--dry-run")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIsNone(json.loads(result.stdout)["checkpoint"])
        self.assertEqual(before, session_path(self.ctx).read_bytes())
        self.assertEqual(entry.encode(), log.read_bytes())

    def test_checkpoint_entry_rejects_unsafe_paths_and_excess_input(self):
        entry = "## HANDOFF\n"
        log = self.root / "quality_reports/shared.md"
        log.write_text(entry)
        (self.root / "linked.md").symlink_to(log)
        (self.root / "linked").symlink_to(log.parent, target_is_directory=True)
        os.link(log, self.root / "alias.md")
        for path in ("linked.md", "linked/shared.md", "alias.md", "../outside.md"):
            result = self.cli("bind-checkpoint", path, "--entry-stdin", stdin=entry)
            self.assertEqual(2, result.returncode, path)
        (self.root / "alias.md").unlink()
        for path in ("linked.md", "linked/shared.md", "off"):
            self.assertEqual(2, self.cli("bind-checkpoint", path, "--entry-stdin", stdin=entry).returncode)
        log.write_text("Z" * (1024 * 1024 + 1))
        failed = self.cli("bind-checkpoint", str(log), "--entry-stdin", stdin=log.read_text())
        self.assertEqual(2, failed.returncode)
        self.assertIn("1 MiB", failed.stderr)
        self.assertFalse((self.root / ".clo-author").exists())

    def test_invalid_entry_metadata_cannot_turn_into_a_whole_file_read(self):
        log = self.root / "SESSION_REPORT.md"
        entry = "## CHOSEN\n"
        log.write_text(entry + "## OTHER\n")
        binding = self.bind_entry(entry)
        for field, value in (("path", log.name), ("path", None), ("start_byte", False),
                             ("start_byte", -1), ("end_byte", 1.0), ("end_byte", 10 ** 100),
                             ("end_byte", 0), ("sha256", None), ("sha256", "0" * 64)):
            with self.subTest(field=field, value=value):
                invalid = dict(binding, **{field: value})
                update_state(self.ctx, lambda state: state.update(checkpoint=invalid))
                result = evaluate({"hook_event_name": "PreCompact"}, self.ctx)
                self.assertEqual("document_unavailable", result.reason)
                self.assertNotIn("excerpt", load_state(self.ctx)["snapshot"]["checkpoint"])
                self.assertIn("unavailable", self.restore())

    def test_changed_deleted_or_linked_entry_is_unavailable_but_plan_survives(self):
        log = self.root / "SESSION_REPORT.md"
        plan = self.root / "plan.md"
        plan.write_text("MY PLAN")
        self.assertEqual(0, self.cli("bind-plan", plan.name).returncode)
        entry = "## CHOSEN\n" + "z" * 9000 + "end\n"
        target = self.root / "secret.md"
        target.write_text(entry)
        for when in ("before", "after"):
            for change in ("same-length edit beyond excerpt", "truncated", "missing", "symlink", "hardlink"):
                with self.subTest(when=when, change=change):
                    log.write_text(entry)
                    self.bind_entry(entry)
                    if when == "after":
                        handle({"hook_event_name": "PreCompact"}, self.ctx)
                    log.unlink()
                    if change == "symlink":
                        log.symlink_to(target)
                    elif change == "hardlink":
                        os.link(target, log)
                    elif change == "truncated":
                        log.write_text(entry[:-4])
                    elif change != "missing":
                        log.write_text(entry[:-4] + "new\n")
                    if when == "before":
                        capture = evaluate({"hook_event_name": "PreCompact"}, self.ctx)
                        self.assertEqual("document_unavailable", capture.reason)
                        self.assertNotIn("CHOSEN", session_path(self.ctx).read_text())
                    restored = self.restore()
                    self.assertIn("MY PLAN", restored)
                    self.assertIn("unavailable", restored)
                    self.assertNotIn("CHOSEN", restored)
                    if log.exists():
                        log.unlink()
        self.assertEqual(entry, target.read_text())

    def test_long_multibyte_entry_has_bounded_snapshot_and_output(self):
        log = self.root / "SESSION_REPORT.md"
        entry = "## 交接 📈\r\n" + "收益率" * 4800 + "\r\n"
        log.write_bytes(("旧\n" * 24000 + entry + "## OTHER\n").encode())
        self.bind_entry(entry)
        handle({"hook_event_name": "PreCompact"}, self.ctx)
        restored = self.restore()
        self.assertIn("交接 📈", restored)
        self.assertNotIn("�", load_state(self.ctx)["snapshot"]["checkpoint"]["excerpt"])
        self.assertNotIn("�", restored)
        self.assertNotIn("OTHER", restored)
        self.assertIn("truncated", restored)
        self.assertLessEqual(len(restored), MAX_MESSAGE_CHARS)
        self.assertLess(session_path(self.ctx).stat().st_size, 12000)

    def test_large_checkpoints_restore_bounded_excerpts(self):
        plan = self.root / "quality_reports/plans/plan.md"
        plan.write_text("SELECTED " + "x" * 50000)
        checkpoint = self.root / "checkpoint.md"
        checkpoint.write_text("CHECKPOINT " + "y" * 50000)
        self.assertEqual(self.cli("bind-plan", str(plan)).returncode, 0)
        self.assertEqual(self.cli("bind-checkpoint", str(checkpoint)).returncode, 0)
        handle({"hook_event_name": "PreCompact"}, self.ctx)
        restored = handle({"hook_event_name": "SessionStart", "source": "resume"}, self.ctx)
        self.assertIn("SELECTED", restored)
        self.assertIn("CHECKPOINT", restored)
        self.assertIn("truncated", restored)
        self.assertLessEqual(len(restored), MAX_MESSAGE_CHARS)
        self.assertLess(restored.index("plan: quality_reports/plans/plan.md"), restored.index("plan excerpt:"))
        self.assertLess(restored.index("checkpoint: checkpoint.md"), restored.index("plan excerpt:"))
        self.assertEqual(MAX_MESSAGE_CHARS, 2500)
        self.assertLess(session_path(self.ctx).stat().st_size, 20000)

    def test_restore_budget_preserves_both_long_document_identities(self):
        ctx = context_from_event({"cwd": str(self.root), "session_id": '"' * 256}, "codex")
        update_state(ctx, lambda state: state.update(snapshot={"expires_at": time.time() + 60,
                     "plan": {"path": "plans/" + "p" * 1500 + "/plan.md", "excerpt": "FIRST " + "x" * 6000},
                     "checkpoint": {"path": "checkpoints/" + "c" * 1500 + "/checkpoint.md", "excerpt": "SECOND " + "y" * 6000}}))
        message = handle({"hook_event_name": "SessionStart", "source": "resume"}, ctx)
        self.assertLessEqual(len(message), 2500)
        self.assertIn("/plan.md [path truncated]", message)
        self.assertIn("/checkpoint.md [path truncated]", message)
        self.assertIn("FIRST", message)
        self.assertIn("SECOND", message)
        self.assertLess(message.index("checkpoint: checkpoints/"), message.index("plan excerpt:"))

    def test_plan_binding_rejects_outside_and_symlink_and_can_unbind(self):
        plan = self.root / "plan.md"
        plan.write_text("A plan")
        link = self.root / "link.md"
        link.symlink_to(plan)
        self.assertEqual(self.cli("bind-plan", str(link)).returncode, 2)
        self.assertEqual(self.cli("bind-plan", "/tmp/outside.md").returncode, 2)
        self.assertEqual(self.cli("bind-plan", str(plan)).returncode, 0)
        self.assertEqual(self.cli("bind-plan", "off").returncode, 0)
        self.assertNotIn("bound_plan", load_state(self.ctx))

    def test_cli_normalizes_freeze_paths_and_off_remains_available(self):
        result = self.cli("freeze", "./scripts")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(load_state(self.ctx)["guards"]["freeze"]["allowed_paths"], [str(self.root / "scripts")])
        self.assertEqual(self.cli("careful", "on").returncode, 0)
        self.assertEqual(self.cli("freeze", "off").returncode, 0)
        self.assertFalse(load_state(self.ctx)["guards"]["freeze"]["active"])
        self.assertTrue(load_state(self.ctx)["guards"]["careful"]["active"])
        self.assertEqual(self.cli("careful", "off").returncode, 0)
        self.assertFalse(load_state(self.ctx)["guards"]["careful"]["active"])

    def test_session_end_clears_only_target_with_bounded_advisory_errors(self):
        self.seed()
        other = Context(self.root, self.root, "claude", "task-a")
        self.seed(other)
        start = time.monotonic()
        self.assertEqual(handle({"hook_event_name": "SessionEnd"}, self.ctx), "")
        self.assertLess(time.monotonic() - start, 3)
        self.assertEqual(load_state(self.ctx), {})
        self.assertTrue(load_state(other))
        self.assertEqual(handle({"hook_event_name": "Stop"}, other), "")
        self.assertTrue(load_state(other))

    def test_expired_snapshot_is_not_restored(self):
        update_state(self.ctx, lambda state: state.update(snapshot={"expires_at": time.time() - 1,
                     "plan": {"path": "plan.md", "excerpt": "EXPIRED WORK"}}))
        self.assertNotIn("EXPIRED WORK", handle({"hook_event_name": "SessionStart", "source": "resume"}, self.ctx))


if __name__ == "__main__":
    unittest.main()
