"""Exercise the native Stata evidence contract without requiring a Stata license."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.stata_evidence import compare


FIT = """fit-1\tterms\tx _cons
fit-1\tb\t 1.00000000000000000e+00\t-2
fit-1\tV\t4\t.1\t.1\t1
fit-1\ts.N\t2
fit-1\ts.F\t.
fit-1\tcmd\tregress
fit-1\tdepvar\ty
fit-1\tabsvars\t
fit-1\tclustvar\t
fit-1\tvce\trobust
"""
HEADER = "loan,year,in_sample\n"
ROWS = ["0008,2019,1\n", "8,2019,1\n", "0008,2020,0\n"]
SAMPLE = "samples/fit-1.csv"
TABLE = "name,value\nx,1\n_cons,-2\n"


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.before, self.after = (Path(temp.name) / side for side in ("before", "after"))
        self.spec = {"models": ["fit-1"], "samples": "samples/{model}.csv",
                     "keys": ["loan", "year"], "indicator": "in_sample", "exports": ["table.csv"]}
        for side in (self.before, self.after):
            (side / "samples").mkdir(parents=True)
            (side / SAMPLE).write_text(HEADER + "".join(ROWS))
            (side / "_b1.tsv").write_text(FIT)
            (side / "table.csv").write_text(TABLE)

    def check(self):
        result = compare(self.before, self.after, self.spec)
        self.assertNotIn("0008,2019", json.dumps(result, allow_nan=False))
        return result

    def test_live_membership_is_an_unordered_set_of_string_tuples(self):
        (self.after / SAMPLE).write_text(HEADER + "".join(reversed(ROWS)))
        result = self.check()
        self.assertEqual(result["status"], "match")
        m = result["models"][0]
        self.assertEqual((m["n_before"], m["n_after"], m["terms"], m["covariances"]), (2, 2, 2, 4))
        self.assertEqual((m["max_abs_b"], m["max_abs_se"], m["max_abs_V"]), (0, 0, 0))
        self.assertEqual(result["exports"][0]["sha256_before"], result["exports"][0]["sha256_after"])

    def test_same_count_substitution_and_no_identifier_disclosure(self):
        (self.after / SAMPLE).write_text(HEADER + "0008,2019,1\n8,2019,0\n0008,2020,1\n")
        result = self.check()
        self.assertEqual(result["status"], "different")
        self.assertIn("removed 1, added 1", result["models"][0]["differences"][0])
        self.assertNotIn("0008", str(result["models"][0]))

    def test_filtered_exports_without_an_indicator_and_omitted_terms(self):
        del self.spec["indicator"]
        for side in (self.before, self.after):
            (side / SAMPLE).write_text("loan,year\n0008,2019\n8,2019\n")
            (side / "_b1.tsv").write_text(FIT.replace("4\t.1\t.1\t1", "4\t0\t0\t0").replace("-2", "0"))
        self.assertEqual(self.check()["status"], "match")

    def test_matrix_and_metadata_diagnostics(self):
        for original, changed, diagnostic, metric, expected in (
            ("1.00000000000000000e+00", "1.00000000000000001", "b[x]", "max_abs_b", 1e-17),
            ("4\t.1\t.1", "4\t.3\t.3", "V[x, _cons]", "max_abs_V", .2),
            ("4\t.1", "9\t.1", "V[x, x]", "max_abs_se", 1),
            ("x _cons", "_cons x", "names or order", "max_abs_b", None),
            ("s.F\t.", "s.F\t.a", "s.F", "max_abs_se", 0),
            ("robust", "ols", "vce", "max_abs_V", 0),
        ):
            with self.subTest(field=diagnostic):
                (self.after / "_b1.tsv").write_text(FIT.replace(original, changed))
                result = self.check()
                self.assertEqual(result["status"], "different")
                self.assertIn(diagnostic, result["models"][0]["differences"][0])
                self.assertEqual(result["models"][0][metric], expected)

    def test_export_label_and_order_are_significant(self):
        for changed in (TABLE.replace("x,", "exposure,"), "name,value\n_cons,-2\nx,1\n"):
            (self.after / "table.csv").write_text(changed)
            result = self.check()
            self.assertEqual(result["status"], "different")
            self.assertEqual(result["models"][0]["status"], "match")
            self.assertEqual(result["exports"][0]["status"], "different")

    def test_ambiguous_or_incomplete_sample(self):
        for text in ("", HEADER, HEADER + "".join(ROWS[:1]), HEADER + "".join(ROWS + ROWS[:1]),
                     HEADER + "1,2019,1\n2,2019,1,extra\n", "loan,loan,in_sample\n",
                     HEADER + "1,2019,1\n2,2019,1\n3,2019,2\n",
                     HEADER + "1,2019,1\n2,2019,1\n3,2019,\n",
                     HEADER + ".a,2019,1\n8,2019,1\n", HEADER + "1,2019,1\n2,,1\n",
                     HEADER + '"1,2019,1\n2,2019,1\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                (self.after / SAMPLE).write_text(text)
                self.check()

    def test_invalid_estimation_records(self):
        for text in ("", FIT + FIT, FIT.replace("fit-1", "fit-2"),
                     FIT + FIT.replace("fit-1", "fit-2"), FIT.replace("x _cons", "x x"),
                     FIT.replace("\t-2", ""), FIT.replace("4\t.1", "-4\t.1"),
                     FIT.replace("4\t.1", "4"), FIT.replace("s.N\t2", "s.N\t1.5"),
                     FIT.replace("s.N\t2", "s.N\t."), FIT.replace("s.F\t.", "s.F\tNaN"),
                     FIT.replace("regress", ""), FIT.replace("fit-1\tvce\trobust\n", ""),
                     *(FIT.replace("-2", x) for x in (".", ".a", "NaN", "inf", "1e999", "1e-999", "1_2"))):
            with self.subTest(text=text), self.assertRaises(ValueError):
                (self.after / "_b1.tsv").write_text(text)
                self.check()

    def test_model_order_and_multiple_samples(self):
        self.spec["models"].append("fit-2")
        second = FIT.replace("fit-1", "fit-2")
        for root in (self.before, self.after):
            (root / "_b1.tsv").write_text(FIT + second)
            (root / "samples/fit-2.csv").write_text(HEADER + "".join(ROWS))
        self.assertEqual([r["model"] for r in self.check()["models"]], ["fit-1", "fit-2"])
        (self.after / "_b1.tsv").write_text(second + FIT)
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            self.check()

    def test_unexpected_or_missing_samples(self):
        (self.after / "samples/extra.csv").write_text(HEADER + "".join(ROWS))
        with self.assertRaisesRegex(ValueError, "unexpected sample"):
            self.check()
        (self.after / "samples/extra.csv").unlink()
        (self.after / SAMPLE).unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.check()

    def test_missing_empty_or_linked_exports(self):
        path = self.after / "table.csv"
        path.write_text("")
        with self.assertRaisesRegex(ValueError, "Empty export"):
            self.check()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "regular evidence file"):
            self.check()
        path.symlink_to(self.before / "table.csv")
        with self.assertRaisesRegex(ValueError, "regular evidence file"):
            self.check()


if __name__ == "__main__":
    unittest.main()
