"""Real disposable Git remotes; no network calls or Overleaf writes."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import overleaf_sync as sync
from framework.runtime.context import Context
from framework.runtime.guard import check


class OverleafTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="overleaf sync test ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "research"
        (self.root / "manuscript").mkdir(parents=True)
        (self.root / "PROJECT.md").write_text("fixture")
        (self.root / "manuscript/main.tex").write_text("Local working draft\n")
        (self.root / "Bibliography_base.bib").write_text("Local bibliography\n")
        (self.root / "manuscript/private.txt").write_text("must not upload")
        self.seed = self.base / "seed"
        self.seed.mkdir()
        self.git(self.seed, "init", "-b", "main")
        self.git(self.seed, "config", "user.name", "Fixture")
        self.git(self.seed, "config", "user.email", "fixture@localhost")
        (self.seed / "main.tex").write_text("Original coauthor draft\n")
        (self.seed / "coauthor.txt").write_text("preserve unmapped remote file")
        self.git(self.seed, "add", ".")
        self.git(self.seed, "commit", "-m", "fixture")
        self.remote = self.base / "remote.git"
        self.git(self.base, "clone", "--bare", str(self.seed), str(self.remote))
        self.config = {"url": "https://git@git.overleaf.com/abcdef123", "branch": None,
                       "main": "main.tex", "files": {"manuscript/main.tex": "main.tex",
                       "Bibliography_base.bib": "Bibliography_base.bib"}, "delete": []}
        self.write_config()
        # Only this in-process test seam substitutes a disposable local bare remote.
        # The production CLI accepts exclusively validated Overleaf Cloud URLs.
        self.addCleanup(patch.stopall)
        patch.object(sync, "normalize_url", return_value=str(self.remote)).start()
        self.client = sync.Sync(self.root)
        self.client.state.mkdir(parents=True, exist_ok=True)
        self.initial = self.git(self.remote, "rev-parse", "HEAD").strip()

    def git(self, cwd, *args):
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout.decode()

    def write_config(self):
        path = self.root / sync.STATE / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(sync.encoded(self.config))

    def prepare(self):
        with self.client.locked():
            return self.client.prepare()

    def push(self, result):
        with self.client.locked():
            return self.client.push(result["plan"], "I approve this exact fixture plan", "test PI message")

    def head(self):
        return self.git(self.remote, "rev-parse", "HEAD").strip()

    def test_prepare_no_upload_and_push_exact_selected_tree(self):
        result = self.prepare()
        self.assertEqual("awaiting_explicit_PI_approval", result["status"])
        folder = Path(result["review"]).parent
        self.assertEqual(self.initial, self.head())
        self.assertFalse((self.root / ".git").exists())
        self.assertTrue((folder / "files/coauthor.txt").is_file())
        self.assertFalse((folder / "files/private.txt").exists())
        self.assertIn("Original coauthor draft", (folder / "diff.patch").read_text())
        outcome = self.push(result)
        self.assertEqual("pushed", outcome["status"])
        self.assertEqual(outcome["commit"], self.head())
        self.assertEqual("Local working draft\n", self.git(self.remote, "show", "HEAD:main.tex"))
        self.assertEqual("preserve unmapped remote file", self.git(self.remote, "show", "HEAD:coauthor.txt"))
        self.assertNotIn("private", self.git(self.remote, "ls-tree", "-r", "--name-only", "HEAD"))
        self.assertEqual("up_to_date", self.prepare()["status"])
        with self.assertRaisesRegex(sync.SyncError, "consumed"):
            self.push(result)

    def test_missing_approval_refuses_before_network_or_consumption(self):
        result = self.prepare()
        for approval, reference in (("", "message"), ("yes", ""), (" ", "message")):
            with patch.object(self.client, "connect", side_effect=AssertionError("network")):
                with self.assertRaisesRegex(sync.SyncError, "PI approval"):
                    self.client.push(result["plan"], approval, reference)
        self.assertFalse((Path(result["review"]).parent / "attempt.json").exists())
        self.assertEqual(self.initial, self.head())

    def test_local_change_refuses_and_consumes_attempt(self):
        result = self.prepare()
        (self.root / "manuscript/main.tex").write_text("Later edit")
        with self.assertRaisesRegex(sync.SyncError, "Local sources changed"):
            self.push(result)
        self.assertEqual(self.initial, self.head())
        (self.root / "manuscript/main.tex").write_text("Local working draft\n")
        with self.assertRaisesRegex(sync.SyncError, "consumed"):
            self.push(result)

    def test_changed_config_refuses(self):
        result = self.prepare()
        self.config["files"]["Bibliography_base.bib"] = "refs.bib"
        self.write_config()
        with self.assertRaisesRegex(sync.SyncError, "Configuration changed"):
            self.push(result)
        self.assertEqual(self.initial, self.head())

    def test_changed_layout_refuses_and_consumes_approval(self):
        from framework.project_layout import DEFAULT
        result = self.prepare()
        layout = json.loads(json.dumps(DEFAULT))
        layout["manuscript"]["figures"] = "FiguresNew"
        (self.root / "project-layout.json").write_text(json.dumps(layout))
        with patch.object(self.client, "connect", side_effect=AssertionError("network")):
            with self.assertRaisesRegex(sync.SyncError, "layout changed"):
                self.push(result)
        self.assertEqual(self.initial, self.head())
        with self.assertRaisesRegex(sync.SyncError, "consumed"):
            self.push(result)

    def test_configured_paper_sources_prepare_and_push(self):
        from framework.project_layout import DEFAULT
        layout = json.loads(json.dumps(DEFAULT))
        layout["manuscript"].update(directory="paper", figures="Figures", bibliography="paper/references.bib")
        (self.root / "project-layout.json").write_text(json.dumps(layout))
        (self.root / "manuscript").rename(self.root / "paper")
        (self.root / "Bibliography_base.bib").rename(self.root / "paper/references.bib")
        self.config["files"] = {"paper/main.tex": "main.tex", "paper/references.bib": "references.bib"}
        self.write_config()
        result = self.prepare()
        self.assertEqual(self.initial, self.head())
        self.assertEqual("pushed", self.push(result)["status"])
        self.assertEqual("Local bibliography\n", self.git(self.remote, "show", "HEAD:references.bib"))

    def test_remote_drift_refuses_and_pull_preserves_local(self):
        result = self.prepare()
        (self.seed / "main.tex").write_text("New coauthor edit")
        self.git(self.seed, "add", ".")
        self.git(self.seed, "commit", "-m", "coauthor")
        self.git(self.seed, "push", str(self.remote), "main")
        remote_head = self.head()
        with self.assertRaisesRegex(sync.SyncError, "Overleaf changed"):
            self.push(result)
        self.assertEqual(remote_head, self.head())
        with self.client.locked():
            incoming = self.client.pull()
        self.assertEqual("New coauthor edit", (Path(incoming["snapshot"]) / "files/main.tex").read_text())
        self.assertEqual("Local working draft\n", (self.root / "manuscript/main.tex").read_text())

    def test_tampered_plan_and_preview_refused(self):
        result = self.prepare()
        folder = Path(result["review"]).parent
        (folder / "diff.patch").write_text("misleading diff")
        with self.assertRaisesRegex(sync.SyncError, "Preview changed"):
            self.push(result)
        result = self.prepare()
        plan_path = Path(result["review"]).parent / "plan.json"
        value = json.loads(plan_path.read_text())
        value["tree"] = "0" * 40
        plan_path.write_bytes(sync.encoded(value))
        with self.assertRaisesRegex(sync.SyncError, "Plan has changed"):
            self.push(result)
        self.assertEqual(self.initial, self.head())

    def test_changed_review_bundle_and_summary_refused(self):
        for name, data in (("files/main.tex", "Unapproved preview revision"),
                           ("files/new.tex", "Unapproved preview addition"),
                           ("review.md", "Misleading summary")):
            result = self.prepare()
            (Path(result["review"]).parent / name).write_text(data)
            with self.subTest(name=name), self.assertRaisesRegex(sync.SyncError, "Preview"):
                self.push(result)
            self.assertEqual(self.initial, self.head())
        result = self.prepare()
        (Path(result["review"]).parent / "files/coauthor.txt").unlink()
        with self.assertRaisesRegex(sync.SyncError, "Preview"):
            self.push(result)
        self.assertEqual(self.initial, self.head())

    def test_git_push_rejection_consumes_approval(self):
        result = self.prepare()
        original = self.client.network_git
        def reject(config, *args):
            if "push" in args:
                raise sync.SyncError("fixture push rejected")
            return original(config, *args)
        with patch.object(self.client, "network_git", side_effect=reject):
            with self.assertRaisesRegex(sync.SyncError, "push rejected"):
                self.push(result)
        record = json.loads((Path(result["review"]).parent / "attempt.json").read_text())
        self.assertEqual("failed_or_unconfirmed", record["status"])
        self.assertIn("commit", record)
        with self.assertRaisesRegex(sync.SyncError, "consumed"):
            self.push(result)
        self.assertEqual(self.initial, self.head())

    def test_normal_git_rejection_for_edit_racing_after_fetch(self):
        result = self.prepare()
        original = self.client.network_git
        def concurrent_edit(config, *args):
            if "push" in args:
                (self.seed / "main.tex").write_text("Racing coauthor edit")
                self.git(self.seed, "add", ".")
                self.git(self.seed, "commit", "-m", "racing edit")
                self.git(self.seed, "push", str(self.remote), "main")
            return original(config, *args)
        with patch.object(self.client, "network_git", side_effect=concurrent_edit):
            with self.assertRaisesRegex(sync.SyncError, "Git operation failed"):
                self.push(result)
        self.assertEqual("Racing coauthor edit", self.git(self.remote, "show", "HEAD:main.tex"))

    def test_rewrites_rejected_and_pushurl_cannot_hide_direct_url_rewrite(self):
        result = self.prepare()
        alternate = self.base / "alternate.git"
        self.git(self.base, "clone", "--bare", str(self.seed), str(alternate))
        # Explicit pushurl means named-remote pushing stays on the reviewed URL,
        # whereas pushing the literal URL would follow pushInsteadOf elsewhere.
        self.client.git("config", "remote.overleaf.pushurl", str(self.remote))
        self.client.git("config", "url." + str(alternate) + ".pushInsteadOf", str(self.remote))
        self.push(result)
        self.assertNotEqual(self.initial, self.head())
        self.assertEqual(self.initial, self.git(alternate, "rev-parse", "HEAD").strip())
        self.client.git("config", "--unset", "remote.overleaf.pushurl")
        with self.assertRaisesRegex(sync.SyncError, "URL rewrites"):
            self.prepare()

    def test_exact_scoped_redirect_policy_and_single_ref_push(self):
        result = self.prepare()
        url = "https://git@git.overleaf.com/abc"
        self.client.git("config", "http.https://git.overleaf.com/.followRedirects", "true")
        actual = self.client.network_git({"url": url}, "config", "--get-urlmatch", "http.followRedirects", url)
        self.assertEqual(b"false\n", actual)
        # Persistent mirror/followTags settings cannot widen an approved push.
        self.client.git("config", "remote.overleaf.mirror", "true")
        self.client.git("config", "push.followTags", "true")
        self.client.git("-c", "user.name=Fixture", "-c", "user.email=fixture@localhost",
                        "tag", "-a", "private-tag", self.initial, "-m", "private")
        self.push(result)
        refs = self.git(self.remote, "for-each-ref", "--format=%(refname)").splitlines()
        self.assertEqual(["refs/heads/main"], refs)

    def test_hardlinks_and_case_colliding_directories_refused(self):
        path = self.root / "manuscript/main.tex"
        os.link(path, self.root / "duplicate.tex")
        with self.assertRaisesRegex(sync.SyncError, "regular, unlinked"):
            self.prepare()
        (self.root / "duplicate.tex").unlink()
        self.config["files"] = {"manuscript/main.tex": "A/main.tex", "Bibliography_base.bib": "a/refs.bib"}
        self.config["main"] = "A/main.tex"
        self.write_config()
        with self.assertRaisesRegex(sync.SyncError, "Case-colliding"):
            self.prepare()

    def test_source_budget_checked_before_allocating_excess_bytes(self):
        config = sync.configuration(self.root)
        calls = []
        original = sync.read_regular
        def observed(path, limit=sync.MAX_FILE):
            calls.append((path.name, limit))
            return original(path, limit)
        with patch.object(sync, "MAX_TOTAL", 10), patch.object(sync, "read_regular", side_effect=observed):
            with self.assertRaisesRegex(sync.SyncError, "size limit"):
                self.client.sources(config)
        self.assertEqual([("Bibliography_base.bib", 10)], calls)

    def test_case_aliases_cannot_select_excluded_directories(self):
        for directory in ("talks", "quarto", "replication"):
            path = self.root / "manuscript" / directory / "private.tex"
            path.parent.mkdir()
            path.write_text("excluded project material")
            source = "manuscript/" + directory.upper() + "/private.tex"
            self.config["files"] = {"manuscript/main.tex": "main.tex", source: "private.tex"}
            self.write_config()
            with self.subTest(directory=directory), self.assertRaisesRegex(sync.SyncError, "working-paper"):
                sync.configuration(self.root)

    def test_expired_plan_and_failure_cannot_be_retried(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        with patch.object(sync, "now", return_value=old):
            result = self.prepare()
        with self.assertRaisesRegex(sync.SyncError, "expired"):
            self.push(result)
        result = self.prepare()
        with patch.object(self.client, "connect", side_effect=sync.SyncError("network failure")):
            with self.assertRaisesRegex(sync.SyncError, "network failure"):
                self.push(result)
        with self.assertRaisesRegex(sync.SyncError, "consumed"):
            self.push(result)
        self.assertEqual(self.initial, self.head())

    def test_only_explicit_deletions_remove_remote_files(self):
        (self.seed / "obsolete.tex").write_text("old")
        self.git(self.seed, "add", ".")
        self.git(self.seed, "commit", "-m", "obsolete fixture")
        self.git(self.seed, "push", str(self.remote), "main")
        self.config["delete"] = ["obsolete.tex"]
        self.write_config()
        result = self.prepare()
        self.assertIn("deleted file", Path(result["diff"]).read_text())
        self.push(result)
        files = self.git(self.remote, "ls-tree", "-r", "--name-only", "HEAD")
        self.assertNotIn("obsolete.tex", files)
        self.assertIn("coauthor.txt", files)

    def test_missing_file_path_traversal_case_collision_and_symlink_refused(self):
        original = dict(self.config["files"])
        for source, target in (("data/raw/data.tex", "data.tex"),
                               ("manuscript/../secret.tex", "main.tex"),
                               ("manuscript/.env", "credentials.tex"),
                               ("manuscript/main.tex", "../main.tex"),
                               ("manuscript/missing.tex", "missing.tex"),
                               ("manuscript/replication/code.tex", "code.tex"),
                               ("manuscript/TALKS/private.tex", "private.tex"),
                               ("manuscript/QuArTo/private.tex", "private.tex"),
                               ("manuscript/REPLICATION/private.tex", "private.tex")):
            self.config["files"] = dict(original, **{source: target})
            self.write_config()
            with self.assertRaises((sync.SyncError, FileNotFoundError)):
                self.prepare()
        self.config["files"] = dict(original, **{"manuscript/other.tex": "MAIN.tex"})
        self.write_config()
        with self.assertRaisesRegex(sync.SyncError, "Duplicate"):
            self.prepare()
        self.config["files"] = original
        self.write_config()
        path = self.root / "manuscript/main.tex"
        path.unlink()
        path.symlink_to(self.seed / "main.tex")
        with self.assertRaisesRegex(sync.SyncError, "(?i)symlinks"):
            self.prepare()
        self.assertEqual(self.initial, self.head())

    def test_lock_rejects_concurrent_operations(self):
        with self.client.locked():
            with self.assertRaisesRegex(sync.SyncError, "Another Overleaf"):
                with sync.Sync(self.root).locked():
                    self.fail("concurrent lock acquired")

    def test_branch_master_is_discovered(self):
        self.git(self.remote, "branch", "-m", "main", "master")
        result = self.prepare()
        plan = json.loads((Path(result["review"]).parent / "plan.json").read_text())
        self.assertEqual("master", plan["branch"])
        self.push(result)


class UrlAndGuardTests(unittest.TestCase):
    def test_url_rejects_credentials_and_unexpected_destinations(self):
        for value in ("https://git:TOKEN@git.overleaf.com/abc", "https://git.overleaf.com.evil/abc",
                      "http://git.overleaf.com/abc", "https://git.overleaf.com/abc?token=secret",
                      "/tmp/remote.git", "https://user@git.overleaf.com/abc"):
            with self.assertRaises(sync.SyncError):
                sync.normalize_url(value)
        self.assertEqual("https://git@git.overleaf.com/abc", sync.normalize_url("https://git.overleaf.com/abc"))

    def test_direct_push_guards_across_hosts(self):
        with tempfile.TemporaryDirectory(prefix="overleaf guard ") as temporary:
            root = Path(temporary).resolve()
            subprocess.run(["git", "init", str(root)], capture_output=True, check=True)
            subprocess.run(["git", "-C", str(root), "remote", "add", "paper", "https://git@git.overleaf.com/abc"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "url.https://git.overleaf.com/abc.pushInsteadOf",
                            "https://example.org/project.git"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "--add", "url.https://git.overleaf.com/abc.pushInsteadOf",
                            "paperlink"], check=True)
            for host, tool in (("codex", "exec_command"), ("claude", "Bash")):
                context = Context(root, root, host, "fixture-session")
                for command in ("git push overleaf main", "git push paper main", "git push",
                                "git push --no-verify https://git@git.overleaf.com/abc HEAD:main",
                                "git send-pack https://git.overleaf.com/abc HEAD:main",
                                "env git push paper", "git -C . push paper",
                                "git -c remote.other.url=https://git.overleaf.com/abc push other",
                                "git push https://example.org/project.git HEAD:main",
                                "git push paperlink HEAD:main",
                                "python3 scripts/overleaf_sync.py push --plan abc && echo done",
                                "python3 -B scripts/overleaf_sync.py push --plan abc && echo done",
                                "python3 -X utf8 scripts/overleaf_sync.py push --plan abc && echo done",
                                "env python3 scripts/overleaf_sync.py push --plan abc"):
                    event = {"tool_name": tool, "tool_input": {"command": command}}
                    with self.subTest(host=host, command=command):
                        self.assertIn("explicit PI approval", check(event, context))
                for command in ("git fetch paper", "git push https://github.com/example/repo HEAD:main",
                                "python3 scripts/overleaf_sync.py prepare",
                                "python3 scripts/overleaf_sync.py push --plan abc --pi-approval 'actual instruction' --approval-ref message"):
                    event = {"tool_name": tool, "tool_input": {"command": command}}
                    with self.subTest(host=host, command=command):
                        self.assertEqual("", check(event, context))


if __name__ == "__main__":
    unittest.main()
