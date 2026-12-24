"""Behavioral evidence, identity, preservation, and package regressions."""

import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import explainer_status as explain
import framework_package as package


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="explanation project ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.script = "explorations/model/scripts/main.py"
        self.draft = "quality_reports/explainers/draft.md"
        self.put(self.script, "print('analysis')\n")
        self.put(self.draft, "# Observed sample\nThe log reports 80 rows; excluded entities are unknown.\n")
        self.put("evidence/run.log", "run A\nN = 80\n")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def capture(self, script=None, evidence=None, unknowns=None, run="run A"):
        return explain.capture(self.root, script or self.script, self.draft,
                               ["log=evidence/run.log"] if evidence is None else evidence,
                               unknowns or [], run)

    def check(self, captured, script=None):
        return explain.check(self.root, captured["record"], script or self.script)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts/explainer_status.py"),
                               "--root", str(self.root), *args], capture_output=True, text=True, timeout=10)

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def test_same_names_and_identical_bytes_do_not_share_identity(self):
        paths = [self.script, "scripts/python/main.py", "scripts/stata/main.do", "scripts/R/main.R"]
        records = []
        for path in paths:
            self.put(path, "same bytes\n")
            records.append(self.capture(script=path))
        self.assertEqual(4, len({str(Path(r["record"]).parent.parent) for r in records}))
        for path, record in zip(paths, records):
            self.assertEqual("UNCHANGED", self.check(record, path)["status"])
            wrong = next(p for p in paths if p != path)
            with self.assertRaisesRegex(explain.EvidenceError, "another script"):
                self.check(record, wrong)

    def test_capture_retains_prior_versions_draft_and_sources(self):
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        first = self.capture()
        old_record = (self.root / first["record"]).read_bytes()
        second = self.capture()
        self.assertNotEqual(first["record"], second["record"])
        self.assertEqual(old_record, (self.root / first["record"]).read_bytes())
        for path, data in before.items():
            self.assertEqual(data, (self.root / path).read_bytes())
        paths_before_check = sorted(p.relative_to(self.root) for p in self.root.rglob("*"))
        self.check(first)
        self.assertEqual(paths_before_check, sorted(p.relative_to(self.root) for p in self.root.rglob("*")))

    def test_failed_record_write_keeps_draft_and_prior_version_without_partial_copy(self):
        self.capture()
        self.put(self.draft, "# Revised explanation\n")
        before = self.snapshot()
        # Fail after the versioned Markdown copy has been created.
        with patch.object(explain.json, "dump", side_effect=PermissionError("record write denied")):
            with self.assertRaises(PermissionError):
                self.capture()
        self.assertEqual(before, self.snapshot())

    def test_declared_dependency_roles_and_explanation_changes_are_stale(self):
        evidence = []
        for role in sorted(explain.EVIDENCE_ROLES):
            path = "evidence/" + role + ".txt"
            self.put(path, "original\n")
            evidence.append(role + "=" + path)
        capture = self.capture(evidence=evidence)
        record = json.loads((self.root / capture["record"]).read_text())
        for item in record["artifacts"]:
            path = self.root / item["path"]
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            result = self.check(capture)
            self.assertEqual("STALE", result["status"], item)
            self.assertEqual([item["path"]], [x["path"] for x in result["artifacts"] if x["state"] == "CHANGED"])
            path.write_bytes(original)
        self.assertEqual("UNCHANGED", self.check(capture)["status"])

    def test_undeclared_changes_are_outside_explicit_coverage(self):
        capture = self.capture()
        self.put("scripts/unrelated.py", "unrelated\n")
        result = self.check(capture)
        self.assertEqual("UNCHANGED", result["status"])
        self.assertIn("complete dependency coverage are unverified", result["coverage"])
        self.assertEqual(3, len(result["artifacts"]))

    def test_missing_evidence_never_becomes_retroactively_verified(self):
        capture = self.capture(evidence=["log=evidence/missing.log"])
        self.assertEqual("INCOMPLETE", capture["status"])
        self.put("evidence/missing.log", "N = 80\n")
        result = self.check(capture)
        self.assertEqual("INCOMPLETE", result["status"])
        self.assertIn("UNRECORDED", [x["state"] for x in result["artifacts"]])
        new = self.capture(evidence=["log=evidence/missing.log"])
        self.assertEqual("UNCHANGED", new["status"])

    def test_absent_support_run_and_declared_gaps_remain_unknown(self):
        result = self.capture(evidence=[], run=None)
        self.assertEqual("INCOMPLETE", result["status"])
        self.assertEqual(2, len(result["unknowns"]))
        capture = self.capture(unknowns=["Estimator exclusions NOT INSTRUMENTED"])
        self.put(self.script, "changed\n")
        result = self.check(capture)
        self.assertEqual("STALE", result["status"])
        self.assertTrue(result["incomplete"])
        self.assertEqual(["Estimator exclusions NOT INSTRUMENTED"], result["unknowns"])

    def test_removed_recorded_file_is_incomplete(self):
        capture = self.capture()
        (self.root / "evidence/run.log").unlink()
        self.assertEqual("INCOMPLETE", self.check(capture)["status"])

    def test_project_relocation_preserves_relative_identity(self):
        capture = self.capture()
        moved = self.root / "new parent" / "moved"
        moved.parent.mkdir()
        import shutil
        for name in ("explorations", "quality_reports", "evidence"):
            shutil.copytree(self.root / name, moved / name)
        self.assertEqual("UNCHANGED", explain.check(moved, capture["record"], self.script)["status"])
        self.assertNotIn(str(self.root), (self.root / capture["record"]).read_text())

    def test_unsafe_paths_and_duplicate_evidence_rejected_without_output(self):
        for path in ("../escape", "/tmp/escape", "./evidence/run.log", "a//b", "a\\b", ".git/config"):
            with self.subTest(path=path), self.assertRaises(explain.EvidenceError):
                self.capture(evidence=["log=" + path])
        for evidence in (["log=evidence/run.log", "output=evidence/run.log"], ["helper=" + self.script], ["script=evidence/run.log"]):
            with self.assertRaises(explain.EvidenceError):
                self.capture(evidence=evidence)
        self.assertFalse(list((self.root / explain.REPORTS).rglob("evidence.json")))

    def test_symlink_input_and_output_ancestors_are_not_followed(self):
        (self.root / "evidence/link.log").symlink_to(self.root / "evidence/run.log")
        with self.assertRaises(explain.EvidenceError):
            self.capture(evidence=["log=evidence/link.log"])
        draft = (self.root / self.draft).read_text()
        (self.root / self.draft).unlink()
        (self.root / explain.REPORTS).rmdir()
        outside = self.root / "outside"
        outside.mkdir()
        (self.root / explain.REPORTS).symlink_to(outside, target_is_directory=True)
        self.draft = "draft.md"
        self.put(self.draft, draft)
        with self.assertRaises(explain.EvidenceError):
            self.capture()
        self.assertEqual([], list(outside.iterdir()))

    def test_replaced_dependency_symlink_is_unavailable(self):
        capture = self.capture()
        path = self.root / "evidence/run.log"
        path.unlink()
        path.symlink_to(self.root / self.script)
        result = self.check(capture)
        self.assertEqual("INCOMPLETE", result["status"])
        self.assertIn("UNAVAILABLE", [x["state"] for x in result["artifacts"]])

    def test_malformed_records_and_wrong_binding_return_two(self):
        capture = self.capture()
        path = self.root / capture["record"]
        original = json.loads(path.read_text())
        mutations = [lambda d: d.update(schema_version=True),
                     lambda d: d.update(unknowns=None),
                     lambda d: d.update(artifacts=[]),
                     lambda d: d["artifacts"][0].update(role=[]),
                     lambda d: d["artifacts"][0].update(bytes=True),
                     lambda d: d["artifacts"][0].update(sha256="abc"),
                     lambda d: d["artifacts"][0].update(path="../outside"),
                     lambda d: d["artifacts"][-1].update(path=self.draft),
                     lambda d: d["artifacts"].append(d["artifacts"][0])]
        for mutate in mutations:
            data = json.loads(json.dumps(original)); mutate(data)
            path.write_text(json.dumps(data))
            result = self.cli("check", capture["record"], "--script", self.script, "--json")
            self.assertEqual(2, result.returncode, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        path.write_text('{"schema_version":1,"schema_version":1}')
        self.assertEqual(2, self.cli("check", capture["record"], "--script", self.script).returncode)

    def test_nonregular_record_does_not_block(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFO unavailable")
        path = self.root / explain.REPORTS / "fifo.json"
        os.mkfifo(path)
        result = self.cli("check", str(path.relative_to(self.root)), "--script", self.script)
        self.assertEqual(2, result.returncode)

    def test_cli_findings_are_advisory_and_errors_are_distinct(self):
        capture = self.capture(unknowns=["No estimator log"])
        result = self.cli("check", capture["record"], "--script", self.script, "--json")
        self.assertEqual(0, result.returncode)
        self.assertEqual("INCOMPLETE", json.loads(result.stdout)["status"])
        self.put(self.script, "changed\n")
        result = self.cli("check", capture["record"], "--script", self.script, "--json")
        self.assertEqual(0, result.returncode)
        self.assertEqual("STALE", json.loads(result.stdout)["status"])
        self.assertEqual(2, self.cli("check", "missing.json", "--script", self.script).returncode)
        self.assertEqual(2, self.cli("capture", "--script", "missing.py", "--explanation", self.draft).returncode)

    def test_cli_version_paths_and_read_only_check_results(self):
        gap = "Intermediate count not recorded"
        saved = self.cli("capture", "--script", self.script, "--explanation", self.draft,
                         "--evidence", "log=evidence/run.log", "--run-context", "run A",
                         "--unknown", gap, "--json")
        self.assertEqual(0, saved.returncode, saved.stderr)
        record = json.loads(saved.stdout)["record"]
        self.assertFalse(Path(record).is_absolute())
        self.assertEqual("evidence.json", Path(record).name)
        copy = Path(record).with_name("explanation.md")
        self.assertEqual((self.root / self.draft).read_bytes(), (self.root / copy).read_bytes())

        other = "scripts/other.py"
        self.put(other, (self.root / self.script).read_text())
        self.put("evidence/run.log", "revised\n")
        before = self.snapshot()
        checked = self.cli("check", record, "--script", self.script, "--json")
        self.assertEqual(0, checked.returncode, checked.stderr)
        result = json.loads(checked.stdout)
        self.assertEqual("STALE", result["status"])
        self.assertTrue(result["incomplete"])
        self.assertEqual([gap], result["unknowns"])
        copies = [a["path"] for a in result["artifacts"] if a["role"] == "explanation"]
        self.assertEqual([copy.as_posix()], copies)
        wrong = self.cli("check", record, "--script", other, "--json")
        self.assertEqual(2, wrong.returncode)
        self.assertEqual("", wrong.stdout)
        self.assertIn("another script", wrong.stderr)
        self.assertEqual(before, self.snapshot())


class ExplainerPackageTests(unittest.TestCase):
    def test_distribution_contains_helper_role_and_skill_resources(self):
        files = package.load_release(ROOT)
        for name in ("scripts/explainer_status.py", "framework/agents/explainer.md",
                     "framework/skills/explain/workflow.md",
                     "framework/skills/explain/templates/explainer-doc.md",
                     "framework/skills/explain/references/evidence.md"):
            self.assertIn(name, files)
        rendered = package.render(ROOT)
        for name in (".claude/skills/explain/SKILL.md", ".agents/skills/explain/SKILL.md",
                     ".claude/agents/explainer.md", ".codex/agents/clo-explainer.toml"):
            self.assertIn(name, rendered)

    def test_incomplete_distribution_rejected_but_pre_explainer_release_loads(self):
        with tempfile.TemporaryDirectory(prefix="explainer release ") as folder:
            root = Path(folder).resolve()
            for name, item in package.load_release(ROOT).items():
                package.put(root, name, item)
            for name in ("framework/distribution/claude-defaults.json", "framework/distribution/codex-defaults.json"):
                package.put(root, name, package.read_file(ROOT, name))
            manifest = root / "framework/distribution.json"
            data = json.loads(manifest.read_text())
            data["managed"].remove("scripts/explainer_status.py")
            manifest.write_text(json.dumps(data))
            with self.assertRaisesRegex(package.PackageError, "Required runtime dependency omitted"):
                package.load_release(root)
            # Older schema-2 packages need not contain the newly optional workflow/helper.
            (root / "framework/skills/explain/workflow.md").unlink()
            data["managed"].remove("framework/skills/explain/workflow.md")
            data.update(schema_version=2, exclude=[])
            manifest.write_text(json.dumps(data))
            registry = root / "framework/manifest.json"
            prior = json.loads(registry.read_text())
            prior["skills"] = [x for x in prior["skills"] if x["name"] != "explain"]
            prior["agents"] = [x for x in prior["agents"] if x["name"] != "explainer"]
            registry.write_text(json.dumps(prior))
            self.assertNotIn("scripts/explainer_status.py", package.load_release(root, baseline=True))


if __name__ == "__main__":
    unittest.main()
