"""Check the Stata template's single-run evidence and attempt-history contracts."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "framework/skills/analyze/templates/stata-script-structure.do"
REFERENCE = ROOT / "framework/skills/tools/references/stata-reproduce.md"
sys.path.insert(0, str(ROOT))
from scripts.stata_reproduce import validate


class StataHistoryExampleTests(unittest.TestCase):
    def test_two_columns_match_dispatch_and_export_order(self):
        # Inspect only the opt-in loan example. Native execution is a separate check.
        source = TEMPLATE.read_text()
        example = source.split("\n/*\n", 1)[1].split("\n*/\n", 1)[0]
        code = re.sub(r"///\s*\n\s*", " ", example)
        columns = re.search(r'local columns "([^"]+)"', code)[1].split()
        fits = re.findall(r"eststo (\w+): reghdfe spread_bp (.+?) if (.+)", code)
        self.assertEqual([name for name, _, _ in fits], ["baseline", "with_leverage"])
        self.assertEqual(columns, [name for name, _, _ in fits])
        self.assertEqual(code.count("foreach spec_id of local columns {"), 2)
        self.assertIn("esttab `columns' using", code)
        self.assertIn('"table,column,spec_id,run_id,outcome,label,units" _n', code)
        self.assertIn("""`table',`column',`spec_id',`spec_id'-`batch',spread_bp,Loan spread,basis points""", code)
        self.assertEqual(fits[0][1].split(), ["exposed", "log_assets"])
        self.assertEqual(fits[1][1].split(), fits[0][1].split() + ["leverage"])
        self.assertEqual(fits[0][2], fits[1][2])

    def test_capture_survives_invalid_coefficient_and_precedes_history_write(self):
        source = TEMPLATE.read_text()
        actions = [
            "isid loan_id", "local estimator_rc = _rc", "if !`estimator_rc' {",
            "local fit_rc = _rc", "local n_fit = e(N)", "estimates save",
            "frame put loan_id if e(sample)", "frame `used_loans': isid loan_id",
            "frame `used_loans': quietly count", "if r(N) != `n_fit' error 459",
            "frame `used_loans': save", "local evidence_rc = _rc", "file open `record'",
            "cond(`fit_rc', `fit_rc', `evidence_rc')", "exit `first_rc'", "esttab `columns'",
            "file open `map'",
        ]
        positions = [source.index(action) for action in actions]
        self.assertEqual(positions, sorted(positions))
        self.assertNotRegex(source[positions[3]:positions[5]], r"\b(?:continue|exit)\b")
        self.assertIn("local evidence_rc 0", source)
        self.assertNotIn("stata_reproduce.py", source)

    def test_on_demand_config_matches_ordinary_outputs(self):
        guide = REFERENCE.read_text()
        spec = json.loads(guide.split("~~~json\n")[1].split("\n~~~")[0])
        validate(spec)
        source = TEMPLATE.read_text()

        def local(name):
            return re.search(rf'(?m)^local {name}\s+"([^"]+)"', source)[1]

        out = local("out").replace("`slug'", local("slug"))
        batch = local("batch")
        self.assertEqual(spec["models"], [s + "-" + batch for s in local("columns").split()])
        self.assertEqual(spec["keys"], ["loan_id"])
        self.assertIn(f'use "{spec["inputs"][0]}"', source)
        for key, command in (("objects", "estimates save"), ("samples", "frame `used_loans': save")):
            path = spec[key].replace(out, "`out'").replace("{model}", "`run_id'")
            self.assertIn(f'{command} "{path}"', source)
        table = local("table").replace("`batch'", batch)
        mapping = local("mapping").replace("`out'", out).replace("`batch'", batch)
        self.assertEqual(spec["exports"], [f"{out}/tables/{table}", mapping])

    def test_readiness_is_default_and_comparison_is_explicit(self):
        for path in ("rules/language-policy.md", "references/coding-standards-stata.md",
                     "skills/analyze/workflow.md", "skills/review/templates/code-review-16-categories.md"):
            with self.subTest(path=path):
                text = (ROOT / "framework" / path).read_text()
                self.assertIn("B1 readiness", text)
                self.assertIn("paired B1 comparison only on explicit request", text)
        self.assertIn("No hook invokes this workflow", REFERENCE.read_text())

    def test_driver_imports_results_and_failures(self):
        do = TEMPLATE.read_text()
        self.assertNotIn("python:", do)
        self.assertIn("local fit_rc = _rc", do)
        self.assertIn("if `fit_rc' exit `fit_rc'", do)
        self.assertIn('confirm new file "`result\'"', do)
        self.assertIn('",,,`fit_rc\'" _n', do)
        self.assertIn('"spec_id,run_id" _n', do)
        self.assertEqual(do.count("%25.17e"), 2)
        header = re.search(r'"(run_id,spec_id,[^"]+)" _n', do)[1]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            output = Path("explorations/demo/output")
            (root / output / "logs").mkdir(parents=True)

            def history(action, run, *args):
                cmd = [sys.executable, "-B", str(ROOT / "scripts/spec_history.py"),
                       action, "demo", "--run", run, *args]
                proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=20)
                self.assertEqual(proc.returncode, 0, proc.stderr)

            for run, values in (("R1", f"{-1e-7:25.17e},{0.001:25.17e},{50:21d},0"),
                                ("R2", ",,,2000")):
                log = output / "logs" / (run + ".log")
                result = log.with_suffix(".csv")
                history("start", run, "--spec", "S1", "--timing", "unknown",
                        "--estimand", "coefficient on d", "--weights", "unweighted",
                        "--model", "y on d", "--sample", "panel",
                        "--inference", "cluster unit", "--log", log.as_posix())
                (root / log).write_text("Synthetic Stata handoff\n")
                (root / result).write_text(f"{header}\n{run},S1,{values}\n")
                history("finish", run, "--from-csv", result.as_posix())

            rows = (root / output / "spec_history.jsonl").read_text().splitlines()
            start, result, retry, failure = map(json.loads, rows)
            self.assertEqual((start["run_id"], retry["run_id"]), ("R1", "R2"))
            self.assertEqual(float(result["estimate"]), -1e-7)
            self.assertEqual(float(result["uncertainty"].split()[-1]), 0.001)
            self.assertEqual(int(result["n"]), 50)
            self.assertIn("2000", failure["failure"])
            self.assertNotIn("estimate", failure)
