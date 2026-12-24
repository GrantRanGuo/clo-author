"""Exercise the installed CLI contract using only disposable exploration files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/spec_history.py"


class HistoryTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory(prefix="specification project ")
        self.addCleanup(project.cleanup)
        self.root = Path(project.name)
        self.exploration = self.root / "explorations/loans"
        self.exploration.mkdir(parents=True)
        self.output = self.exploration / "output"
        self.log = self.output / "fit log.txt"
        self.history = self.output / "spec_history.jsonl"
        self.plan = self.root / "plan.csv"
        self.attempts = self.root / "attempts.csv"
        self.plan.write_text("spec_id\nbase\n")
        self.attempts.write_text("spec_id,run_id\nbase,a\n")

    def cli(self, *args, code=0):
        out = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=self.root,
                             capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, code, (args, out.stdout, out.stderr))
        self.assertNotIn("Traceback", out.stderr)
        return json.loads(out.stdout) if out.stdout else None

    def start(self, run="a", spec="base", timing="before", model="OLS", log=None,
              slug="loans", code=0):
        return self.cli("start", slug, "--spec", spec, "--run", run, "--timing", timing,
                        "--estimand", "mean change (bp)", "--model", model, "--weights", "equal",
                        "--sample", "eligible loans", "--inference", "clustered by firm",
                        "--log", log or self.log.relative_to(self.root).as_posix(), code=code)

    def result(self, run="a", estimate="0", code=0):
        return self.cli("finish", "loans", "--run", run, "--estimate=" + estimate,
                        "--n", "50", "--uncertainty", "SE 0.2", code=code)

    def decide(self, run="a", decision="exclude", code=0):
        return self.cli("decide", "loans", "--run", run, "--decision", decision,
                        "--reason", "Reported in sensitivity appendix", code=code)

    def check(self, code=1):
        return self.cli("check", "loans", "--plan", "plan.csv",
                        "--attempts", "attempts.csv", code=code)

    def test_stata_csv_result_failure_and_underscored_slug(self):
        slug = "loans_2026"
        self.exploration.rename(self.root / "explorations" / slug)
        output = f"explorations/{slug}/output"
        header = "run_id,spec_id,estimate,se,n,rc\n"
        for run, data in (("a", " -1.23456789012345678e-03 , .0230 ,  50  , 0"),
                          ("b", " , , ,2000")):
            self.start(run=run, slug=slug, log=f"{output}/{run}.log")
            csv_name = f"{output}/{run}.csv"
            (self.root / csv_name).write_text(header + f"{run},base,{data}\n")
            event = self.cli("finish", slug, "--run", run, "--from-csv", csv_name)
            if run == "a":
                self.assertEqual(event["estimate"], "-1.23456789012345678e-03")
                self.assertEqual(event["uncertainty"], "SE .0230")
                self.assertEqual(event["n"], "50")
            else:
                self.assertEqual(event["failure"], "Stata rc=2000")
                self.assertNotIn("estimate", event)

    def test_stata_csv_rejects_ambiguous_or_invalid_results_before_append(self):
        self.start()
        original = self.history.read_bytes()
        csv_name = "explorations/loans/output/fit.csv"
        path = self.root / csv_name
        header = "run_id,spec_id,estimate,se,n,rc\n"
        valid = "a,base,0,0,10,0\n"
        cmd = ("finish", "loans", "--run", "a", "--from-csv", csv_name)
        for row in ("", valid * 2, "other,base,0,0,10,0", "a,other,,,,2000",
                    "a,base,0,0,10", "a,base,0,0,10,0,x", "a,base,.,0,10,0",
                    "a,base,0,-1,10,0", "a,base,0,NaN,10,0", "a,base,0,1,0,0",
                    "a,base,0,1,10,9", "a,base,,,,", "a,base,,,,0"):
            path.write_text(header + row)
            self.cli(*cmd, code=2)
        path.write_text(header.replace("se,", "n,") + valid)
        self.cli(*cmd, code=2)
        path.write_text(header + valid)
        self.cli(*cmd, "--n", "10", code=2)
        self.assertEqual(self.history.read_bytes(), original)
        self.assertEqual(self.cli(*cmd)["uncertainty"], "SE 0")
        self.cli(*cmd, code=2)

    def test_stata_csv_and_external_index_protection(self):
        self.start()
        original = self.history.read_bytes()
        csv_name = "explorations/loans/output/fit.csv"
        other = self.root / "other.csv"
        other.write_text("run_id,spec_id,estimate,se,n,rc\na,base,0,0,55,0\n")
        (self.root / csv_name).symlink_to(other)
        for name in ("other.csv", csv_name, "explorations/loans/output/../../../other.csv"):
            self.cli("finish", "loans", "--run", "a", "--from-csv", name, code=2)
        self.cli("check", "loans", "--plan", "data/mirror/plan.csv", code=2)
        self.cli("check", "loans", "--attempts", "Data/Mirror/attempts.csv", code=2)
        self.assertEqual(original, self.history.read_bytes())

    def test_reconcile_plan_attempts_and_unreported_null(self):
        self.plan.write_text("spec_id\nbase\nfailed\nnever\n")
        self.attempts.write_text("run_id,spec_id,estimate\na,base,0\nb,failed,\nc,other,0\n")
        self.start()
        self.log.write_text("Run a, b and c\n")
        self.result()
        self.decide()
        self.start("b", "failed")
        self.cli("finish", "loans", "--run", "b", "--failure", "No within-firm variation")
        original = self.history.read_bytes()
        record = self.check()
        self.assertEqual(record["status"], "INCOMPLETE")
        self.assertEqual(record["missing_history"], ["c"])
        self.assertEqual(record["failed_runs"], ["b"])
        self.assertEqual(record["required_not_run"], ["never"])
        self.assertEqual(record["required_pending"], ["failed", "never"])
        self.assertEqual(record["outside_plan"], ["other"])
        self.assertEqual(record["unlogged_runs"], [])
        self.assertEqual(original, self.history.read_bytes())
        self.assertEqual(json.loads(original.splitlines()[1])["estimate"], "0")
        self.assertEqual(json.loads(original.splitlines()[2])["decision"], "exclude")

    def test_retries_and_revised_decisions_preserve_history(self):
        self.start()
        self.cli("finish", "loans", "--run", "a", "--failure", "Unavailable input")
        self.result(code=2)
        self.decide(code=2)
        self.start("b")
        self.log.write_text("Retry completed\n")
        exact = "-1.1234567890123456789e-7"
        self.assertEqual(self.result("b", exact)["estimate"], exact)
        self.decide("b", "include")
        saved = self.history.read_bytes()
        self.decide("b", "supersede")
        self.assertEqual(self.check()["required_pending"], ["base"])
        self.start("c")
        self.result("c", "-0.21")
        self.decide("c", "include")
        self.attempts.write_text("run_id,spec_id\na,base\nb,base\nc,base\n")
        report = self.check(0)
        self.assertEqual(report["status"], "RECONCILED")
        self.assertEqual(report["failed_runs"], ["a"])
        self.assertTrue(self.history.read_bytes().startswith(saved))

    def test_missing_sources_and_interrupted_runs_stay_visible(self):
        self.assertEqual(self.check()["missing_sources"], ["history"])
        self.assertFalse(self.output.exists())
        self.result(code=2)
        self.assertFalse(self.output.exists())
        self.start(timing="unknown")
        self.assertEqual(self.check()["open_runs"], ["a"])
        self.assertEqual(self.check()["missing_logs"], ["a"])
        self.log.touch()
        self.result()
        self.assertEqual(self.check()["missing_logs"], ["a"])
        self.assertEqual(self.check()["undecided_runs"], ["a"])
        self.decide()
        self.log.write_text("Evidence\n")
        self.assertEqual(self.check(0)["unknown_timing"], ["a"])
        self.plan.rename(self.root / "old.csv")
        self.assertEqual(self.check()["missing_sources"], ["plan"])
        report = self.cli("check", "loans", code=1)
        self.assertEqual(report["missing_sources"], ["plan", "attempts"])
        self.assertIsNone(report["required_not_run"])

    def test_explicit_exploratory_scope_and_distinct_sources(self):
        self.start(timing="after")
        self.log.write_text("Exploratory fit\n")
        self.result()
        self.decide()
        self.plan.write_text("spec_id\n")
        report = self.check(0)
        self.assertEqual(report["outside_plan"], ["base"])
        self.assertEqual(report["required_not_run"], [])
        self.cli("check", "loans", "--plan", "attempts.csv",
                 "--attempts", "attempts.csv", code=2)

    def test_conflicting_runs_and_unlogged_attempts(self):
        self.start(timing="after")
        self.start("b", spec="extra")
        self.attempts.write_text("spec_id,run_id\nother,a\n")
        report = self.check()
        self.assertEqual(report["conflicting_runs"], ["a"])
        self.assertEqual(report["unlogged_runs"], ["b"])

    def test_invalid_inputs_never_replace_existing_rows(self):
        self.start()
        original = self.history.read_bytes()
        self.start(code=2)
        self.start(run="b", model="IV", code=2)
        self.start(run="b", timing="unknown", code=2)
        self.decide(code=2)
        for value in ("NaN", "Inf", "1,000", " "):
            self.result(estimate=value, code=2)
        for value in ("NaN", "SE .", "SE -0.01", "not estimated", "pending"):
            self.cli("finish", "loans", "--run", "a", "--estimate=0", "--n", "12",
                     "--uncertainty", value, code=2)
        for args in (("--failure", "no data", "--n", "3"), ("--estimate", "0"),
                     ("--estimate", "0", "--uncertainty", "SE 0.2", "--n", "0")):
            self.cli("finish", "loans", "--run", "a", *args, code=2)
        self.assertEqual(original, self.history.read_bytes())

    def test_malformed_sources_and_history_are_rejected(self):
        self.start()
        for value in ("spec_id,run_id,run_id\na,b,c\n", "spec_id\nbase\n",
                      "spec_id,run_id\na,b\na,b\n", "run_id,spec_id\na\n"):
            self.attempts.write_text(value)
            self.check(2)
        valid = self.history.read_bytes()
        for invalid in (valid + valid, valid[:-1], valid + b"{\n", valid + b"[]\n",
                        valid.replace(b"{", b'{"event": "result", ')):
            self.history.write_bytes(invalid)
            self.result(code=2)
            self.assertEqual(invalid, self.history.read_bytes())

    def test_unsafe_paths_and_linked_files(self):
        outside = self.root / "outside"
        outside.mkdir()
        for slug in ("../outside", "a/b", ".", "ARCHIVE"):
            self.start(slug=slug, code=2)
        for log in ("../bad", "/bad", "explorations/loans/output/../log",
                    "explorations/loans/output/spec_history.jsonl"):
            self.start(log=log, code=2)
        self.output.symlink_to(outside, target_is_directory=True)
        self.start(code=2)
        self.assertEqual(list(outside.iterdir()), [])
        self.output.unlink()
        self.output.mkdir()
        self.log.symlink_to(self.attempts)
        self.start(code=2)
        self.log.unlink()
        self.history.symlink_to(self.plan)
        self.start(code=2)
        self.history.unlink()
        os.link(self.plan, self.history)
        self.start(code=2)
        self.assertEqual(self.plan.read_text(), "spec_id\nbase\n")
        self.history.unlink()
        self.plan.unlink()
        self.plan.symlink_to(self.attempts)
        self.check(2)

    def test_concurrent_writers_serialize_unique_attempts(self):
        ids = [f"run-{i}" for i in range(8)]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(self.start, ids))
        self.assertEqual(self.check()["open_runs"], ids)


if __name__ == "__main__":
    unittest.main()
