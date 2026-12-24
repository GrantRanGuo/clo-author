"""Behavioral tests for cross-host outcomes, bounded evidence, and failure isolation."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from fixture_copy import copy_test_framework
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import framework_package as package
import hook_status
from framework.runtime import receipts


def append_first_receipt(task):
    root, host, row = task
    # Exercise first creation independently of the runtime's short busy-lock budget.
    with patch.object(receipts, "LOCK_SECONDS", 3.0):
        receipts.append(root, host, row)


class HookDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="clo hook project with spaces ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        copy_test_framework(ROOT, self.root / "framework")
        (self.root / "PROJECT.md").write_text("fixture\n")
        (self.root / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts/run_hook.py", self.root / "scripts/run_hook.py")
        self.configs = {}
        for host, (folder, name) in receipts.HOST_CONFIG.items():
            path = self.root / folder / name
            path.parent.mkdir()
            shutil.copy2(ROOT / "framework/distribution" / (host + "-defaults.json"), path)
            self.configs[host] = path
        (self.root / "nested dir").mkdir()
        self.session = "private-session-Z23"
        self.now = time.time_ns()
        self.environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", CLAUDE_PROJECT_DIR=str(self.root))

    def invoke(self, host, name, event, session=None):
        config = json.loads(self.configs[host].read_bytes())
        cmd = config["hooks"][name][0]["hooks"][0]["command"]
        if isinstance(event, dict):
            event = dict(event, hook_event_name=name, session_id=self.session if session is None else session,
                         cwd=str(self.root))
            event = json.dumps(event)
        return subprocess.run(cmd, shell=True, executable="/bin/bash", input=event, text=not isinstance(event, bytes),
                              cwd=self.root / "nested dir", env=self.environment, capture_output=True, timeout=4)

    def view(self, host="codex", session=None, hours=24):
        return hook_status.inspect(self.root, host, hours, self.session if session is None else session)

    def row(self, host="codex", event="PreToolUse", outcome="acted", reason="allowed",
            tool="Edit", session=None, call="private-call-18", stamp=None):
        return {"v": 1, "time_ns": self.now if stamp is None else stamp, "project": receipts.digest(str(self.root)),
                "host": host, "session": receipts.digest(self.session if session is None else session),
                "config": receipts.project_configs(self.root, host)[0], "event": event,
                "tool": tool, "call": receipts.digest(call) if call else None,
                "handler": receipts.EVENTS[event], "outcome": outcome, "reason": reason}

    def path(self, host="codex"):
        return self.root / ".clo-author/state" / host / "diagnostics"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts/hook_status.py"), "--root", str(self.root), *args],
                              capture_output=True, text=True, env=self.environment, timeout=4)

    def install_status(self):
        for name in ("hook_status.py", "framework_package.py", "sync_adapters.py", "project_integration.py"):
            shutil.copy2(ROOT / "scripts" / name, self.root / "scripts" / name)

    def local_status(self):
        return subprocess.run([sys.executable, str(self.root / "scripts/hook_status.py"), "--json"],
                              cwd=self.root, env=self.environment, capture_output=True, text=True, timeout=4)

    def test_missing_guard_imports_are_named_locally_and_from_an_intact_installation(self):
        self.install_status()
        overleaf, layout = "framework/runtime/overleaf.py", "framework/project_layout.py"
        for missing in ((overleaf,), (layout,), (overleaf, layout), ()):
            for path in (overleaf, layout):
                if path in missing:
                    (self.root / path).unlink(missing_ok=True)
                else:
                    shutil.copy2(ROOT / path, self.root / path)
            for location in ("local", "external"):
                with self.subTest(missing=missing, location=location):
                    result = self.local_status() if location == "local" else self.cli("--json")
                    self.assertEqual(0, result.returncode, result.stderr)
                    report = json.loads(result.stdout)
                    runtime = report["runtime"]
                    self.assertEqual(dict.fromkeys(missing, "missing_or_nonregular"), runtime["issues"])
                    self.assertEqual("incomplete" if missing else "present", runtime["runner_files"])
                    self.assertEqual("present", runtime["receipt_files"])
                    self.assertEqual("unverified", report["host_trust"])
                    for host in report["hosts"]:
                        self.assertEqual("matches_package", host["declarations"]["PreToolUse"])
                        self.assertFalse(host["sessions"])
        self.assertFalse((self.root / ".clo-author").exists())

    def test_past_runner_evidence_does_not_mask_a_missing_import(self):
        denied = self.invoke("codex", "PreToolUse", {"tool_name": "Write",
                                                   "tool_input": {"file_path": "data/raw/input.csv"}})
        self.assertEqual(2, denied.returncode)
        (self.root / "framework/runtime/overleaf.py").unlink()
        report = json.loads(self.cli("--host", "codex", "--json").stdout)
        self.assertEqual("incomplete", report["runtime"]["runner_files"])
        self.assertEqual("unverified", report["host_trust"])
        pre = report["hosts"][0]["sessions"][0]["events"]["PreToolUse"]
        self.assertEqual({"denied": 1}, pre["outcomes"])
        self.assertEqual("runner_entry_observed", pre["exposure"])
        self.assertIn("runner files=incomplete", self.cli().stdout)

    def test_status_does_not_load_guard_dependencies_or_follow_their_links(self):
        self.install_status()
        marker = self.root / "executed"
        target = self.root / "unexpected.py"
        target.write_text("from pathlib import Path\nPath(__file__).resolve().with_name('executed').touch()\nraise RuntimeError()\n")
        for name in ("framework/runtime/overleaf.py", "framework/project_layout.py"):
            path = self.root / name
            path.unlink()
            path.symlink_to(target)
        for result in (self.local_status(), self.cli("--json")):
            self.assertEqual(0, result.returncode, result.stderr)
            status = json.loads(result.stdout)["runtime"]
            self.assertEqual({"framework/runtime/overleaf.py": "unsafe_or_unreadable",
                              "framework/project_layout.py": "unsafe_or_unreadable"}, status["issues"])
            self.assertEqual("incomplete", status["runner_files"])
        self.assertFalse(marker.exists())

    def test_status_is_read_only_and_reports_empty_scope_for_both_adapters(self):
        out = self.cli("--json")
        self.assertEqual(0, out.returncode, out.stderr)
        report = json.loads(out.stdout)
        self.assertEqual({"claude", "codex"}, {h["host"] for h in report["hosts"]})
        for host in report["hosts"]:
            self.assertEqual(5, len(host["declarations"]))
            self.assertEqual({"matches_package"}, set(host["declarations"].values()))
            self.assertEqual(("empty", []), (host["store"], host["sessions"]))
        self.assertFalse((self.root / ".clo-author").exists())
        self.assertEqual(2, self.cli("--session", self.session).returncode)
        self.assertEqual(2, self.cli("--hours", "0").returncode)

    def test_configured_commands_retain_responses_and_record_distinct_outcomes(self):
        targets = self.root / "scripts/private-target-Z23.do"
        targets.write_text("display 1\n")
        for host in ("codex", "claude"):
            def tool(path):
                if host == "codex":
                    return {"tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: " + path + "\n+private-payload-Z23\n*** End Patch"}}
                return {"tool_name": "Write", "tool_input": {"file_path": path, "content": "private-payload-Z23"}}
            event = dict(tool("scripts/private-target-Z23.do"), tool_use_id="private-call-Z23")
            allowed = self.invoke(host, "PreToolUse", event)
            self.assertEqual((0, "", ""), (allowed.returncode, allowed.stdout, allowed.stderr))
            denied = self.invoke(host, "PreToolUse", tool("data/raw/private-target-Z23.csv"))
            self.assertEqual(2, denied.returncode)
            self.assertIn("Raw inputs are immutable", denied.stderr)
            invalid = self.invoke(host, "PreToolUse", {"tool_name": [], "tool_input": {}})
            self.assertEqual(2, invalid.returncode)
            self.assertNotIn("Traceback", invalid.stderr)
            clean = self.invoke(host, "PostToolUse", event)
            self.assertEqual((0, "", ""), (clean.returncode, clean.stdout, clean.stderr))
            targets.write_text("display \"/Users/example/local\"\n")
            lint = self.invoke(host, "PostToolUse", event)
            self.assertEqual(0, lint.returncode)
            self.assertIn("additionalContext", json.loads(lint.stdout)["hookSpecificOutput"])
            targets.write_text("display 1\n")
            skipped = self.invoke(host, "PostToolUse", tool("notes.md"))
            self.assertEqual((0, "", ""), (skipped.returncode, skipped.stdout, skipped.stderr))
            self.assertIn(self.session, self.invoke(host, "SessionStart", {}).stdout)
            self.assertIn("no plan/checkpoint", self.invoke(host, "PreCompact", {}).stdout)
            self.assertEqual(0, self.invoke(host, "SessionEnd", {}).returncode)
            summary = self.view(host)["sessions"][0]["events"]
            self.assertEqual({"acted": 1, "denied": 1, "error": 1}, summary["PreToolUse"]["outcomes"])
            self.assertEqual({"acted": 2, "skipped": 1}, summary["PostToolUse"]["outcomes"])
            self.assertEqual("no_bound_documents", summary["PreCompact"]["last"]["reason"])
            self.assertEqual("session_cleared", summary["SessionEnd"]["last"]["reason"])
            self.assertEqual(0, self.invoke(host, "SessionEnd", {}).returncode)
            latest_end = self.view(host)["sessions"][0]["events"]["SessionEnd"]["last"]
            self.assertEqual(("skipped", "no_session_state"), (latest_end["outcome"], latest_end["reason"]))
            raw = (self.path(host) / receipts.CURRENT).read_text()
            for secret in (self.session, "private-target-Z23", "private-payload-Z23", "private-call-Z23", str(self.root), "immutable"):
                self.assertNotIn(secret, raw)
            self.assertEqual(0o600, stat.S_IMODE((self.path(host) / receipts.CURRENT).stat().st_mode))

    def test_invalid_json_and_absent_identity_are_unattributed(self):
        result = self.invoke("codex", "PreToolUse", "[BROKEN")
        self.assertEqual(2, result.returncode)
        result = self.invoke("codex", "SessionStart", {}, session="")
        self.assertEqual(0, result.returncode)
        self.assertIn("no actual session ID", result.stdout)
        summary = hook_status.inspect(self.root, "codex", 24)
        self.assertEqual({"error": 1, "skipped": 1}, summary["unattributed_outcomes"])
        self.assertEqual([], summary["sessions"])

    def test_lifecycle_state_error_remains_advisory(self):
        self.invoke("claude", "SessionStart", {})
        state = self.root / ".clo-author/state/claude" / (receipts.digest(self.session) + ".json")
        state.write_text("{corrupt")
        result = self.invoke("claude", "PreCompact", {})
        self.assertEqual(0, result.returncode)
        self.assertIn("could not be accessed safely", result.stdout)
        last = self.view("claude")["sessions"][0]["events"]["PreCompact"]["last"]
        self.assertEqual(("error", "state_unavailable"), (last["outcome"], last["reason"]))

    def test_checkpoint_revalidation_is_advisory_and_receipts_exclude_entry_content(self):
        report = self.root / "SESSION_REPORT.md"
        shutil.copy2(ROOT / "scripts/session_guards.py", self.root / "scripts/session_guards.py")
        for host in receipts.HOST_CONFIG:
            entry = "## Private handoff Z23\n"
            report.write_text("## Unrelated\n" + entry)
            bind = subprocess.run(
                [sys.executable, "-B", "scripts/session_guards.py", "--host", host, "--session", self.session,
                 "bind-checkpoint", report.name, "--entry-stdin"],
                cwd=self.root, text=True, input=entry, capture_output=True, timeout=4)
            self.assertEqual(0, bind.returncode, bind.stderr)
            digest = json.loads(bind.stdout)["checkpoint"]["sha256"]
            self.assertEqual(0, self.invoke(host, "PreCompact", {}).returncode)
            result = self.invoke(host, "SessionStart", {"source": "compact"})
            self.assertIn(entry.strip(), result.stdout)
            self.assertNotIn("Unrelated", result.stdout)
            report.write_text("## Unrelated\n## Changed handoff Z23\n")
            for event in ("SessionStart", "PreCompact"):
                result = self.invoke(host, event, {"source": "resume"})
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertIn("unavailable", result.stdout)
                self.assertNotIn("Z23\n", result.stdout)
                last = self.view(host)["sessions"][0]["events"][event]["last"]
                self.assertEqual(("error", "document_unavailable"), (last["outcome"], last["reason"]))
            raw = (self.path(host) / receipts.CURRENT).read_text()
            for private in (report.name, "Z23", digest):
                self.assertNotIn(private, raw)

    def test_configuration_reports_absent_custom_disabled_invalid_and_local(self):
        main = self.configs["claude"]
        original = json.loads(main.read_text())
        main.write_text('{"hooks":{}}')
        self.assertEqual({"absent"}, set(self.view("claude")["declarations"].values()))
        local = main.with_name("settings.local.json")
        local.write_text(json.dumps(original))
        main.unlink()
        self.assertEqual({"matches_package"}, set(self.view("claude")["declarations"].values()))
        main.write_text('{"disableAllHooks":true}')
        self.assertEqual({"disabled_in_project_file"}, set(self.view("claude")["declarations"].values()))
        main.write_text("{broken")
        self.assertIsNone(self.view("claude")["config_sha256"])
        local.unlink()
        main.unlink()
        self.assertEqual("missing", self.view("claude")["project_config"])
        custom = json.loads(self.configs["codex"].read_text())
        custom["hooks"]["PreToolUse"][0]["matcher"] = "Write"
        custom["hooks"]["SessionStart"][0]["hooks"][0]["enabled"] = False
        custom["hooks"]["PostToolUse"][0]["hooks"][0]["command"] = "touch unexpected-file"
        self.configs["codex"].write_text(json.dumps(custom))
        statuses = self.view()["declarations"]
        self.assertEqual("disabled_declaration", statuses["SessionStart"])
        self.assertEqual("custom_or_other", statuses["PreToolUse"])
        self.assertEqual("custom_or_other", statuses["PostToolUse"])
        self.assertFalse((self.root / "unexpected-file").exists())

    def test_session_time_host_project_and_config_are_isolated(self):
        row = self.row()
        rows = [dict(row, time_ns=self.now - 25 * 3600 * 10**9),
                dict(row, project="0"*64), dict(row, session="1"*64),
                dict(row, config="2"*64), dict(row, config=None)]
        for value in rows:
            receipts.append(self.root, "codex", value)
        receipts.append(self.root, "claude", self.row("claude"))
        report = self.view()
        self.assertEqual({}, report["sessions"][0]["events"]["PreToolUse"]["outcomes"])
        self.assertEqual({"outside_window": 1, "different_project": 1, "other_session": 1,
                          "different_config": 1, "unknown_config": 1}, report["excluded"])
        self.assertEqual({"acted": 1}, self.view("claude")["sessions"][0]["events"]["PreToolUse"]["outcomes"])
        receipts.append(self.root, "codex", row)
        self.configs["codex"].write_bytes(self.configs["codex"].read_bytes()+b"\n")
        self.assertEqual(2, self.view()["excluded"]["different_config"])

    def test_startups_and_old_invocations_do_not_establish_matching_exposure(self):
        for session in ("one", "two", self.session):
            receipts.append(self.root, "codex", self.row(event="SessionStart", reason="session_started", tool="other", session=session))
        scope = self.view()["sessions"][0]
        self.assertEqual("unknown", scope["events"]["PreToolUse"]["exposure"])
        pre = self.row(call="earlier")
        post = self.row(event="PostToolUse", reason="lint_checked", call="later", stamp=self.now+10)
        receipts.append(self.root, "codex", pre)
        receipts.append(self.root, "codex", post)
        receipts.append(self.root, "codex", dict(post, call=None))
        receipts.append(self.root, "codex", dict(post, call=pre["call"]))
        pairs = self.view()["sessions"][0]["file_tool_completions"]
        self.assertEqual({"paired": 1, "without_prior_guard_receipt": 1, "without_call_id": 1}, pairs)
        q = self.view(session="one")["sessions"][0]
        self.assertEqual("unknown", q["events"]["PreToolUse"]["exposure"])

    def test_corrupt_truncated_and_unreadable_segments_are_explicit(self):
        receipts.append(self.root, "codex", self.row())
        path = self.path() / receipts.CURRENT
        with path.open("ab") as f:
            f.write(b'{"bad":1}\npartial')
        report = self.view()
        self.assertEqual(("partial", 2), (report["store"], report["invalid_rows"]))
        self.assertEqual({"acted": 1}, report["sessions"][0]["events"]["PreToolUse"]["outcomes"])
        path.unlink()
        os.mkfifo(path)
        self.assertEqual("unavailable", self.view()["store"])
        self.assertEqual(0, self.cli("--json").returncode)

    def test_store_failure_preserves_policy_deny_and_silent_allow(self):
        directory = self.path()
        directory.parent.mkdir(parents=True)
        decoy = self.root / "decoy"
        decoy.mkdir()
        directory.symlink_to(decoy, target_is_directory=True)
        for path, code in (("data/raw/file.csv", 2), ("scripts/ok.do", 0)):
            result = self.invoke("codex", "PreToolUse", {"tool_name": "Edit", "tool_input": {"file_path": path}})
            self.assertEqual(code, result.returncode)
            if code == 0:
                self.assertEqual(("", ""), (result.stdout, result.stderr))
        self.assertEqual([], list(decoy.iterdir()))
        self.assertEqual("unavailable", self.view()["store"])

    def test_lock_contention_is_bounded_and_keeps_guard_response(self):
        receipts.append(self.root, "codex", self.row())
        with receipts.locked_store(self.root, "codex", write=True):
            denied = self.invoke("codex", "PreToolUse", {"tool_name": "Edit", "tool_input": {"file_path": "data/raw/input.csv"}})
            self.assertEqual(2, denied.returncode)
            self.assertEqual("unavailable", self.view()["store"])
        self.assertEqual(1, len(receipts.read_store(self.root, "codex")[0]))

    def test_hardlinked_log_is_refused_and_private_target_is_preserved(self):
        receipts.append(self.root, "codex", self.row())
        path = self.path() / receipts.CURRENT
        path.unlink()
        protected = self.root / "protected"
        protected.write_text("original")
        os.link(protected, path)
        self.assertEqual("unavailable", self.view()["store"])
        with self.assertRaises(ValueError):
            receipts.append(self.root, "codex", self.row())
        self.assertEqual("original", protected.read_text())

    def test_concurrent_first_writers_share_one_lock(self):
        with ProcessPoolExecutor(max_workers=8, mp_context=multiprocessing.get_context("spawn")) as pool:
            for host in receipts.HOST_CONFIG:
                base = self.row(host)
                for index in range(6):
                    root = self.root / (host + str(index))
                    root.mkdir()
                    rows = [dict(base, project=receipts.digest(str(root)), call=receipts.digest(str(n)))
                            for n in range(8)]
                    list(pool.map(append_first_receipt, [(root, host, row) for row in rows]))
                    saved, state, bad, rotated = receipts.read_store(root, host)
                    self.assertEqual(("available", 0, False), (state, bad, rotated))
                    self.assertCountEqual(rows, saved)

    def test_concurrent_append_during_rotation_retains_both_segments(self):
        base = self.row()
        rows = [dict(base, call=receipts.digest(str(i))) for i in range(20)]
        size = len((json.dumps(base, separators=(",", ":")) + "\n").encode())
        with patch.object(receipts, "MAX_LOG", 12 * size):
            for row in rows[:12]:
                receipts.append(self.root, "codex", row)
            with ThreadPoolExecutor(max_workers=4) as workers:
                list(workers.map(lambda row: receipts.append(self.root, "codex", row), rows[12:]))
            saved, state, bad, rotated = receipts.read_store(self.root, "codex")
            self.assertEqual(("available", 0, True), (state, bad, rotated))
            self.assertEqual({r["call"] for r in rows}, {r["call"] for r in saved})
            self.assertEqual(20, len(saved))
            for row in rows[:5]:
                receipts.append(self.root, "codex", row)
            latest = receipts.read_store(self.root, "codex")[0]
            self.assertEqual(13, len(latest))
            self.assertLessEqual(sum(p.stat().st_size for p in self.path().glob("*.jsonl")), 2 * 12 * size)

    def test_absent_optional_recorder_does_not_break_native_guard(self):
        (self.root / "framework/runtime/receipts.py").unlink()
        denied = self.invoke("claude", "PreToolUse", {"tool_name": "Edit", "tool_input": {"file_path": "data/raw/input.csv"}})
        self.assertEqual(2, denied.returncode)
        self.assertIn("immutable", denied.stderr)
        self.install_status()
        own = self.local_status()
        self.assertEqual(2, own.returncode)
        self.assertIn("--root", own.stderr)
        self.assertNotIn("Traceback", own.stderr)
        external = json.loads(self.cli("--json").stdout)
        self.assertEqual("missing_or_nonregular", external["runtime"]["issues"]["framework/runtime/receipts.py"])
        self.assertEqual("present", external["runtime"]["runner_files"])
        self.assertEqual("incomplete", external["runtime"]["receipt_files"])
        self.assertIn("receipt files=incomplete", self.cli().stdout)

    def test_release_requires_new_diagnostics_files_without_changing_older_baselines(self):
        release = package.load_release(ROOT)
        for name in ("scripts/hook_status.py", "framework/runtime/receipts.py"):
            self.assertIn(name, release)
        for name, item in release.items():
            package.put(self.root, name, item)
        manifest = self.root / "framework/distribution.json"
        settings = json.loads(manifest.read_text())
        current = ("framework/runtime/receipts.py", "framework/runtime/overleaf.py", "framework/project_layout.py")
        for name in current:
            with self.subTest(omitted=name):
                omitted = dict(settings, managed=[p for p in settings["managed"] if p != name])
                manifest.write_text(json.dumps(omitted))
                with self.assertRaisesRegex(package.PackageError, "Required runtime dependency omitted: " + name):
                    package.load_release(self.root)
        settings.pop("required_files")
        settings["managed"].remove("scripts/hook_status.py")
        settings.update(schema_version=2, exclude=list(current))
        manifest.write_text(json.dumps(settings))
        baseline = package.load_release(self.root, baseline=True)
        self.assertNotIn("scripts/hook_status.py", baseline)
        self.assertTrue(set(current).isdisjoint(baseline))

    def test_status_with_external_root_uses_that_projects_defaults_and_matchers(self):
        default = self.root / "framework/distribution/codex-defaults.json"
        local = json.loads(default.read_bytes())
        local["hooks"]["PreToolUse"][0]["matcher"] = "Write"
        self.configs["codex"].write_text(json.dumps(local))
        default.write_text(json.dumps(local))
        receipts.append(self.root, "codex", self.row(event="PostToolUse", reason="lint_checked", tool="Edit"))
        report = self.view()
        self.assertEqual("matches_package", report["declarations"]["PreToolUse"])
        self.assertEqual(0, sum(report["sessions"][0]["file_tool_completions"].values()))
        default.unlink()
        report = self.view()
        self.assertEqual("reference_unavailable", report["project_config"])
        self.assertEqual("unknown", report["declarations"]["PreToolUse"])
        self.assertEqual({"acted": 1}, report["sessions"][0]["events"]["PostToolUse"]["outcomes"])

    def test_first_status_invocation_does_not_write_bytecode_or_state(self):
        self.install_status()
        before = set(self.root.rglob("*"))
        env = self.environment.copy()
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        result = subprocess.run([sys.executable, str(self.root / "scripts/hook_status.py"), "--json"],
                                cwd=self.root, env=env, capture_output=True, text=True, timeout=4)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(before, set(self.root.rglob("*")))
        (self.root / "scripts/run_hook.py").unlink()
        self.assertIn("scripts/run_hook.py", json.loads(self.cli("--json").stdout)["runtime"]["issues"])

    def test_insecure_existing_directory_or_segment_never_receives_new_bytes(self):
        receipts.append(self.root, "codex", self.row())
        path = self.path() / receipts.CURRENT
        before = path.read_bytes()
        for target, bad_mode, good_mode in [(self.path(), 0o755, 0o700), (path, 0o644, 0o600)]:
            target.chmod(bad_mode)
            self.assertEqual("unavailable", self.view()["store"])
            result = self.invoke("codex", "PreToolUse", {"tool_name": "Edit", "tool_input": {"file_path": "data/raw/input"}})
            self.assertEqual(2, result.returncode)
            self.assertEqual(before, path.read_bytes())
            target.chmod(good_mode)

    def test_ambiguous_guard_payload_denies_even_if_last_field_would_skip(self):
        for host in receipts.HOST_CONFIG:
            raw = '{"tool_name":"Write","tool_input":{"file_path":"data/raw/input"},"tool_name":"Read"}'
            for payload in (raw, {"tool_name": "  ", "tool_input": {}}, {"tool_name": " Write ", "tool_input": {}}):
                self.assertEqual(2, self.invoke(host, "PreToolUse", payload).returncode)

    def test_guard_enforces_byte_limit_utf8_and_finite_json(self):
        prefix = b'{"tool_name":"Write","tool_input":{"file_path":"scripts/ok.do"},"extra":'
        oversized = prefix + b'"' + ("数" * 360000).encode("utf-8") + b'"}'
        for host in receipts.HOST_CONFIG:
            for payload in (oversized, prefix + b'"\xff"}', prefix + b'NaN}'):
                result = self.invoke(host, "PreToolUse", payload)
                self.assertEqual(2, result.returncode)
                self.assertNotIn(b"Traceback", result.stderr)
            self.assertEqual(0, self.invoke(host, "PreToolUse", prefix + b'12}').returncode)

    def test_malformed_bound_document_is_reported_as_advisory_error(self):
        for host in receipts.HOST_CONFIG:
            self.invoke(host, "SessionStart", {})
            state = self.root / ".clo-author/state" / host / (receipts.digest(self.session) + ".json")
            data = json.loads(state.read_text())
            data["snapshot"] = {"expires_at": time.time() + 600, "plan": ["malformed"]}
            state.write_text(json.dumps(data))
            result = self.invoke(host, "SessionStart", {"source": "compact"})
            self.assertEqual(0, result.returncode)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual("state_unavailable", self.view(host)["sessions"][0]["events"]["SessionStart"]["last"]["reason"])


if __name__ == "__main__":
    unittest.main()
