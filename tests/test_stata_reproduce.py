"""Exercise the paired-run CLI in disposable projects with synthetic Stata MCP evidence."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts/stata_reproduce.py"
INPUT = "data/cleaned/loans.dta"
SOURCE = "scripts/fit.do"
OBJECT = "estimates/main.ster"
SAMPLE = "samples/main.csv"
TABLE = "tables/results.csv"
FIT = """main\tterms\tx
main\tcmd\tregress
main\tdepvar\ty
main\tabsvars\t
main\tclustvar\t
main\tvce\trobust
main\ts.N\t2
main\tb\t1
main\tV\t4
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReproduceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.cwd = self.work / "runner"
        self.cwd.mkdir()
        self.project = self.work / "research project"
        self.original = self.project / SOURCE
        self.candidate = self.work / "new.do"
        self.data = self.project / INPUT
        self.original.parent.mkdir(parents=True)
        self.data.parent.mkdir(parents=True)
        self.data.write_bytes(b"synthetic panel\x00\xff")
        self.original.write_bytes(b'local root "."\r\n* Original\r\n')
        self.candidate.write_text('local root "."\n* Revised\n')
        self.config = self.work / "pair.json"
        self.spec = {
            "project": self.project.name, "before": SOURCE, "after": "../new.do",
            "root": {"local": "root"}, "inputs": [INPUT], "sha256": {INPUT: sha(self.data)},
            "models": ["main"], "objects": "estimates/{model}.ster",
            "samples": "samples/{model}.csv", "keys": ["loan"], "exports": [TABLE],
        }

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=self.cwd,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def prepare(self, name="pair run"):
        run = self.work / name
        self.config.write_text(json.dumps(self.spec))
        result = self.cli("prepare", self.config, "--run", run)
        self.manifest = json.loads((run / "manifest.json").read_text())
        self.spool = self.cwd / ".statamcp" / ("reproduce-" + self.manifest["token"])
        for side in ("before", "after"):
            self.assertIn(str(self.spool / (side + ".do")), result.stdout)
        return run

    def reject(self, run, error=None):
        result = self.cli("prepare", self.config, "--run", run, code=2)
        self.assertIn("INCOMPLETE", result.stderr)
        if error:
            self.assertIn(error, result.stderr)
        self.assertFalse((run / "manifest.json").exists())
        self.assertFalse((self.cwd / ".statamcp").exists())

    def simulate(self, run):
        """Simulate outputs only. A native Stata installation is unnecessary."""
        for side in ("before", "after"):
            tree = run / side
            (tree / OBJECT).write_bytes(b"stored estimates " + side.encode())
            (tree / SAMPLE).write_text("loan\n0001\n0002\n")
            (tree / TABLE).write_text("term,b\nx,1\n")
            (tree / "_b1.tsv").write_text(FIT)
            marker = self.manifest["token"] + "_" + side
            (tree / "_b1.log").write_text(f"BEGIN {marker}\nCOMPLETE {marker} 19.5\n")

    def compare(self, run, status):
        result = self.cli("compare", run, code={"match": 0, "different": 1, "incomplete": 2}[status])
        self.assertIn(status.upper(), result.stdout)
        report = json.loads((run / "result/report.json").read_text())
        self.assertEqual(report["status"], status)
        self.assertEqual(report["manifest_sha256"], sha(run / "manifest.json"))
        self.assertIn(f"**{status.upper()}**", (run / "result/report.md").read_text())
        if status == "incomplete":
            self.assertIn(report["error"], result.stderr)
            self.assertFalse((run / "result/evidence.json").exists())
        return report

    def test_prepare_isolated_readonly_copies_and_single_use(self):
        originals = {path: path.read_bytes() for path in (self.original, self.candidate, self.data)}
        run = self.prepare()
        self.assertEqual(self.manifest["inputs"], {INPUT: sha(self.data)})
        self.assertEqual((self.spool / "manifest.sha256").read_text(), sha(run / "manifest.json"))
        for side, source in (("before", self.original), ("after", self.candidate)):
            tree = run / side
            for path, original in ((tree / SOURCE, source), (tree / INPUT, self.data)):
                self.assertFalse(path.samefile(original))
                self.assertEqual(path.stat().st_nlink, 1)
                self.assertFalse(path.stat().st_mode & 0o222)
                self.assertEqual(path.read_bytes(), originals[original])
            self.assertEqual(self.manifest["sources"][side], sha(source))
            runner = self.spool / (side + ".do")
            self.assertEqual(runner.read_bytes(), (run / runner.name).read_bytes())
            self.assertEqual(self.manifest["runners"][side], sha(runner))
            body = runner.read_text()
            base = os.path.relpath(tree, self.cwd)
            self.assertIn(f'local root "{base}"', body)
            self.assertIn(f'confirm file "{base}/{INPUT}"', body)
            self.assertLess(body.index("log using"), body.index("BEGIN "))
            self.assertLess(body.index("estimates use"), body.index("COMPLETE "))
            self.assertFalse((tree / "_b1.log").exists())
        manifest = sha(run / "manifest.json")
        self.cli("prepare", self.config, "--run", run, code=2)
        self.assertEqual(sha(run / "manifest.json"), manifest)
        self.assertEqual({p: p.read_bytes() for p in originals}, originals)

    def test_reject_bad_settings_before_staging(self):
        run = self.work / "bad"
        for patch in (
            {"unknown": 1}, {"models": []}, {"keys": ["id", "id"]}, {"indicator": "loan"},
            {"models": ["x;exit"]}, {"root": {"local": "a", "global": "b"}},
            {"root": {"local": "undeclared"}}, {"root": {"prefixes": ["../"]}},
            {"samples": "samples/{model}/keys.csv"}, {"objects": "estimates/main.ster"},
            {"sha256": {INPUT: "0" * 64}}, {"sha256": {TABLE: "0" * 64}},
            {"exports": [INPUT.upper()]}, {"exports": [OBJECT]}, {"exports": ["../escape.csv"]},
            {"exports": ["/absolute"]}, {"exports": ["tables/$macro.csv"]},
            {"exports": ["data/raw/file"]}, {"exports": ["data/mirror/file"]},
            {"exports": ["_b1.tsv"]}, {"exports": ["tables/_B1.log"]},
            {"exports": ["samples/table.csv"]}, {"exports": ["estimates"]},
        ):
            with self.subTest(patch=patch):
                self.config.write_text(json.dumps({**self.spec, **patch}))
                self.reject(run)
                self.assertFalse(run.exists())
        self.config.write_text('{"keys": [],' + json.dumps(self.spec)[1:])
        self.reject(run, "Duplicate JSON property")

    def test_custom_project_layout_and_mirror_protection(self):
        layout = {"schema_version": 1, "manuscript": {
            "directory": "paper", "main": "main.tex", "tables": "exhibits",
            "figures": "figures", "talks": "talks", "bibliography": "Bibliography_base.bib"}}
        (self.project / "project-layout.json").write_text(json.dumps(layout))
        protected = self.project / "paper/exhibits"
        protected.mkdir(parents=True)
        self.config.write_text(json.dumps(self.spec))
        self.reject(protected / "run", "Protected destination")
        mirror = self.project / ".claude/state/data-mirror.json"
        mirror.parent.mkdir(parents=True)
        mirror.write_text(json.dumps({"root": str(self.data.parent)}))
        self.reject(self.work / "other-run", "Protected input")

    def test_protected_destinations_include_both_projects_and_configured_mirror(self):
        self.config.write_text(json.dumps(self.spec))
        for base in (self.project, self.cwd):
            mirror = base / "archive"
            config = base / ".claude/state/data-mirror.json"
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({"root": str(mirror)}))
            for protected in (base / "data/raw", base / "data/mirror", mirror,
                              base / "manuscript/tables", base / "manuscript/figures", base / ".git"):
                with self.subTest(protected=protected):
                    protected.mkdir(parents=True)
                    self.reject(protected / "run", "Protected destination")
                    self.assertEqual(list(protected.iterdir()), [])
            alias = base / "shortcut"
            alias.symlink_to(mirror, target_is_directory=True)
            self.reject(alias / "run")
            self.assertEqual(list(mirror.iterdir()), [])

    def test_reject_unsafe_runner_and_linked_input(self):
        self.config.write_text(json.dumps(self.spec))
        self.reject(self.work / "run$macro")
        run = self.work / "alias"
        run.symlink_to(self.work / "absent", target_is_directory=True)
        self.reject(run)
        self.assertFalse(run.exists())
        real = self.data.rename(self.work / "actual.dta")
        self.data.symlink_to(real)
        self.reject(self.work / "pair")
        self.assertEqual(sha(real), self.spec["sha256"][INPUT])

    def test_stata_spool_cannot_be_redirected(self):
        self.config.write_text(json.dumps(self.spec))
        target = self.project / "data/raw"
        target.mkdir()
        (self.cwd / ".statamcp").symlink_to(target, target_is_directory=True)
        self.cli("prepare", self.config, "--run", self.work / "pair", code=2)
        self.assertEqual(list(target.iterdir()), [])

    def test_candidate_cannot_be_a_symlink(self):
        self.config.write_text(json.dumps(self.spec))
        real = self.candidate.rename(self.work / "actual.do")
        self.candidate.symlink_to(real)
        self.reject(self.work / "pair")

    def test_global_and_quoted_prefixes_redirect_both_entry_points(self):
        for mapping, source, expected in (
            ({"global": "PROJECT"}, 'local root "$PROJECT"', 'global PROJECT "{base}"'),
            ({"prefixes": ["data/"]}, f'use "{INPUT}"', 'use "{base}/' + INPUT + '"'),
        ):
            with self.subTest(mapping=mapping):
                self.spec["root"] = mapping
                for path in (self.original, self.candidate):
                    path.write_text(source + "\n")
                run = self.prepare(next(iter(mapping)))
                for side in ("before", "after"):
                    runner = (run / (side + ".do")).read_text()
                    self.assertIn(expected.format(base=os.path.relpath(run / side, self.cwd)), runner)

    def test_native_tables_include_schema_and_labels_and_preserve_binary_hashes(self):
        self.spec.update(samples="samples/{model}.dta", indicator="included", exports=["tables/results.dta"])
        run = self.prepare()
        self.simulate(run)
        table = "_b1tables/tables/results.dta.csv"
        for side in ("before", "after"):
            tree = run / side
            runner = (run / (side + ".do")).read_text()
            self.assertIn("keep loan included", runner)
            self.assertIn("assert inlist(included, 0, 1)", runner)
            self.assertIn(table + ".schema.csv", runner)
            self.assertIn(table + ".labels.csv", runner)
            (tree / SAMPLE).unlink()
            (tree / "samples/main.dta").write_bytes(b"native sample")
            (tree / "_b1samples/main.csv").write_text("loan,included\n1,1\n2,1\n3,0\n")
            (tree / "tables/results.dta").write_bytes(b"native table")
            (tree / TABLE).rename(tree / table)
            (tree / (table + ".schema.csv")).write_text("name,type\nb,double\n")
            (tree / (table + ".labels.csv")).write_text(f"label\n{side}\n")
            (tree / "_b1.log").touch()
        report = self.compare(run, "different")
        self.assertEqual(report["models"][0]["status"], "match")
        changed = [e["path"] for e in report["exports"] if e["status"] == "different"]
        self.assertEqual(changed, [table + ".labels.csv"])
        evidence = json.loads((run / "result/evidence.json").read_text())
        for name in ("samples/main.dta", "tables/results.dta"):
            self.assertEqual(evidence["after"][name], sha(run / "after" / name))

    def test_match_records_hashes_and_refuses_second_compare(self):
        run = self.prepare()
        self.simulate(run)
        report = self.compare(run, "match")
        self.assertEqual(report["stata"], "19.5")
        self.assertEqual(report["models"][0]["n_before"], 2)
        self.assertEqual(report["exports"][0]["path"], TABLE)
        evidence = json.loads((run / "result/evidence.json").read_text())
        for side in ("before", "after"):
            for name in (OBJECT, SAMPLE, TABLE, "_b1.tsv", "_b1.log"):
                self.assertEqual(evidence[side][name], sha(run / side / name))
        saved = {p: p.read_bytes() for p in (run / "result").iterdir()}
        self.cli("compare", run, code=2)
        self.assertEqual({p: p.read_bytes() for p in saved}, saved)

    def test_different_verdict_names_changed_model_and_export(self):
        run = self.prepare()
        self.simulate(run)
        tree = run / "after"
        (tree / SAMPLE).write_text("loan\n0001\n0003\n")
        (tree / TABLE).write_text("term,b\nx,2\n")
        (tree / "_b1.tsv").write_text(FIT.replace("b\t1", "b\t2"))
        (tree / "_b1.log").touch()
        report = self.compare(run, "different")
        self.assertEqual(report["models"][0]["max_abs_b"], 1)
        self.assertEqual(report["exports"][0]["status"], "different")
        markdown = (run / "result/report.md").read_text()
        for diagnostic in ("main", "removed 1, added 1", "Changed b[x]", TABLE):
            self.assertIn(diagnostic, markdown)
        self.assertNotIn("0003", markdown)

    def test_changed_manifest_rejected_even_with_valid_settings(self):
        run = self.prepare()
        self.simulate(run)
        self.manifest["spec"]["keys"] = ["other"]
        (run / "manifest.json").write_text(json.dumps(self.manifest))
        self.assertIn("manifest", self.compare(run, "incomplete")["error"])

    def test_changed_original_staged_file_or_runner(self):
        for label in ("original", "candidate", "data", "staged-data", "staged-do", "runner", "copy"):
            with self.subTest(file=label):
                run = self.prepare("changed-" + label)
                self.simulate(run)
                path = {
                    "original": self.original, "candidate": self.candidate, "data": self.data,
                    "staged-data": run / "after" / INPUT, "staged-do": run / "before" / SOURCE,
                    "runner": self.spool / "before.do", "copy": run / "after.do",
                }[label]
                contents = path.read_bytes()
                path.chmod(0o600)
                try:
                    path.write_bytes(contents + b"changed")
                    self.compare(run, "incomplete")
                finally:
                    path.write_bytes(contents)

    def test_identical_bytes_via_link_do_not_count_as_independent_files(self):
        for name in ("after/" + INPUT, "before/" + SOURCE, "after/" + TABLE,
                     "after.do", "spool", "before/" + OBJECT):
            with self.subTest(path=name):
                run = self.prepare(name.replace("/", "-"))
                self.simulate(run)
                path = self.spool / "before.do" if name == "spool" else run / name
                real = path.rename(run / "saved")
                if name.endswith(".ster"):
                    os.link(real, path)
                else:
                    path.symlink_to(real)
                self.compare(run, "incomplete")

    def test_require_two_complete_runs_with_ordered_markers_and_matching_numeric_versions(self):
        for problem in ("missing", "reversed", "repeated", "echo", "error", "wrong-side",
                        "invalid-version", "version-mismatch"):
            with self.subTest(problem=problem):
                run = self.prepare(problem)
                self.simulate(run)
                log = run / "after/_b1.log"
                begin, end = log.read_text().splitlines()
                if problem == "missing":
                    log.unlink()
                else:
                    lines = {
                        "reversed": [end, begin], "repeated": [begin, end, end],
                        "echo": [begin, f'. display "{end}"'], "error": [begin, "r(459);", end],
                        "wrong-side": [begin, end.replace("_after", "_before")],
                        "invalid-version": [begin, end.replace("19.5", "19..5")],
                        "version-mismatch": [begin, end.replace("19.5", "18.0")],
                    }[problem]
                    log.write_text("\n".join(lines) + "\n")
                    if problem == "invalid-version":
                        # A simple equality check would accept two malformed versions.
                        other = run / "before/_b1.log"
                        other.write_text(other.read_text().replace("19.5", "19..5"))
                self.compare(run, "incomplete")

    def test_missing_unexpected_or_late_evidence(self):
        for name in (OBJECT, SAMPLE, TABLE, "_b1.tsv", "extra", "late", "old"):
            with self.subTest(problem=name):
                run = self.prepare(name.replace("/", "-"))
                self.simulate(run)
                tree = run / "before"
                if name == "extra":
                    (tree / "estimates/extra.ster").write_bytes(b"unexpected")
                elif name == "late":
                    late = (tree / "_b1.log").stat().st_mtime_ns + 10_000_000_000
                    os.utime(tree / TABLE, ns=(late, late))
                elif name == "old":
                    os.utime(tree / OBJECT, ns=(0, 0))
                else:
                    (tree / name).unlink()
                self.compare(run, "incomplete")

    @unittest.skipUnless(os.name == "posix", "Requires POSIX change times")
    def test_replaced_object_with_preserved_mtime_is_incomplete(self):
        run = self.prepare()
        self.simulate(run)
        # The replacement keeps a valid mtime from inside the run.
        stamp = (run / "after/_b1.log").stat().st_mtime_ns
        old = run / "before" / OBJECT
        new = run / "after" / OBJECT
        shutil.copy2(old, new)
        self.assertEqual(old.stat().st_mtime_ns, new.stat().st_mtime_ns)
        if new.stat().st_ctime_ns <= stamp:
            self.skipTest("Filesystem timestamp resolution cannot distinguish the copy")
        report = self.compare(run, "incomplete")
        self.assertIn(OBJECT, report["error"])


if __name__ == "__main__":
    unittest.main()
