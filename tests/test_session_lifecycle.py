"""Regression tests for host/session isolation and bounded lifecycle recovery."""
import concurrent.futures
import fcntl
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
from framework.runtime.lifecycle import MAX_MESSAGE_CHARS, handle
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

    def cli(self, *args, session="task-a", env=None):
        argv = [sys.executable, str(ROOT / "scripts/session_guards.py"), "--root", str(self.root), "--host", "codex"]
        if session is not None:
            argv += ["--session", session]
        environment = dict(os.environ)
        environment.pop("CODEX_THREAD_ID", None)
        environment.update(env or {})
        return subprocess.run(argv + list(args), cwd=str(self.root), env=environment,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)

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
