"""Check the native do-file's CSV contract with the real history CLI."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "framework/skills/analyze/templates/stata-script-structure.do"


class StataHistoryExampleTests(unittest.TestCase):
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
