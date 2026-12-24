"""Referee arithmetic, including the 20 synthetic reviews collected before S1."""

from copy import deepcopy
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import framework_package as package
from framework import referee_scoring as scoring


DOMAIN = ("contribution", "literature", "substance", "external_validity", "journal_fit")
REDUCED = ("identification", "estimation", "inference", "robustness", "replication")


def record(points=(80,) * 5, rubric="methods/reduced-form", **fields):
    keys = DOMAIN if rubric == "domain" else REDUCED
    return {"rubric_version": 1, "rubric": rubric, "status": "final",
            "dimensions": [{"id": key, "score": value} for key, value in zip(keys, points)],
            **fields}


class RubricTests(unittest.TestCase):
    def test_registry_tracks_all_sections_in_referee_instructions(self):
        registry = scoring.load_registry()
        self.assertEqual(registry["version"], 1)
        domain = (ROOT / "framework/agents/domain-referee.md").read_text()
        methods = (ROOT / "framework/agents/methods-referee.md").read_text()
        headings = {"Reduced-Form": "reduced-form", "Structural": "structural",
                    "Theory-only": "theory-only", "Theory + Empirics": "theory-empirics",
                    "Descriptive / Measurement": "descriptive"}
        expected = {"domain": re.findall(r"^### \d\. (.+) \((\d+)%\)$", domain, re.M)}
        sections = methods.split("## Evaluation Dimensions by Paper Type")[1].split("## Sanity Checks")[0]
        for section in sections.split("### ")[1:]:
            name = section.splitlines()[0].removesuffix(" Papers")
            expected["methods/" + headings[name]] = re.findall(
                r"^\| ([^|]+) \| (\d+)% \|", section, re.M)
        self.assertEqual(len(expected), 6)
        self.assertEqual(set(expected), set(registry["rubrics"]))
        for name, entries in registry["rubrics"].items():
            with self.subTest(rubric=name):
                self.assertEqual([(v["label"], str(v["weight"])) for v in entries.values()],
                                 expected[name])
        self.assertEqual(list(registry["rubrics"]["domain"]), list(DOMAIN))
        self.assertEqual(list(registry["rubrics"]["methods/reduced-form"]), list(REDUCED))
        for source in (domain, methods):
            self.assertEqual(re.findall(r"^\| (90\+|80–89|65–79|< 65) \| (.+?) \|$", source, re.M),
                             [("90+", "Accept"), ("80–89", "Minor Revisions"),
                              ("65–79", "Major Revisions"), ("< 65", "Reject")])
        self.assertEqual(registry["bands"], {"Accept": 90, "Minor Revisions": 80,
                                             "Major Revisions": 65, "Reject": 0})

    def test_each_dimension_alone_has_the_expected_contribution(self):
        for name, entries in scoring.load_registry()["rubrics"].items():
            for key, spec in entries.items():
                with self.subTest(rubric=name, dimension=key):
                    rows = [{"id": k, "score": 100 if k == key else 0} for k in reversed(entries)]
                    result = scoring.calculate(record(rubric=name, dimensions=rows))
                    self.assertEqual(result["score"], str(spec["weight"]))
                    self.assertEqual([r["id"] for r in result["dimensions"]], list(entries))

    def test_corrupt_registry_cannot_supply_a_score(self):
        original = scoring.REGISTRY.read_text()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rubrics.json"
            with patch.object(scoring, "REGISTRY", path):
                self.assertIsNone(scoring.calculate(record())["score"])
                for before, after in [('"weight": 30', '"weight": 31'),
                                      ('"weight": 30', '"weight": true'),
                                      ('"version": 1', '"version": 2'),
                                      ('"version": 1', '"version": 1, "version": 1'),
                                      ('"Accept": 90', '"Accept": 80')]:
                    with self.subTest(replacement=after):
                        path.write_text(original.replace(before, after, 1))
                        result = scoring.calculate(record())
                        self.assertTrue(result["reconciliation_required"])
                        self.assertIsNone(result["calculated_score"])


class CalculationTests(unittest.TestCase):
    def test_archived_referee_calculations(self):
        # These positions follow the original role definitions, independently
        # of the order in the new registry. Only A03 supplied no weights.
        with (ROOT / "tests/fixtures/referee-scores-v1.csv").open(newline="") as source:
            cases = list(csv.DictReader(source))
        self.assertEqual(len({c["case"] for c in cases}), 20)
        mismatches = set()
        for case in cases:
            with self.subTest(case=case["case"]):
                item = record(case["points"].split(), case["rubric"], reported=case["reported"],
                              subtotal=case["subtotal"] or None)
                for row, weight in zip(item["dimensions"], case["weights"].split()):
                    row["weight"] = weight
                original = deepcopy(item)
                result = scoring.calculate(item)
                self.assertEqual(item, original)
                self.assertEqual(result["score"], case["expected"])
                self.assertFalse(result["reconciliation_required"])
                self.assertEqual(result["comparisons"]["reported"]["kind"], case["comparison"])
                self.assertEqual(result["band"], "Reject")
                if case["comparison"] == "mismatch":
                    mismatches.add(case["case"])
                    self.assertIn("arithmetic mismatch", " ".join(result["warnings"]))
        self.assertEqual(mismatches, {"A03-methods", "C01-methods", "C03-methods", "C06-methods"})

    def test_unreported_headline_and_explicit_zero(self):
        result = scoring.calculate(record((0,) * 5))
        self.assertEqual(result["score"], "0")
        self.assertEqual(result["comparisons"], {})
        self.assertEqual(result["warnings"], [])
        result = scoring.calculate(record((0,) * 5, reported=0))
        self.assertEqual(result["comparisons"]["reported"]["value"], "0")

    def test_arithmetic_preserves_input_precision_and_isolates_decimal_context(self):
        points = ["77.5", "88.1234567890123456789012345678901234", "0.015", "99.9999", "100"]
        with localcontext() as context:
            context.prec = 3
            result = scoring.calculate(record(points))
            self.assertEqual(context.prec, 3)
        contributions = [Fraction(p) * w / 100 for p, w in zip(points, (35, 25, 20, 15, 5))]
        self.assertEqual([Fraction(d["contribution"]) for d in result["dimensions"]], contributions)
        self.assertEqual(Fraction(result["score"]), sum(contributions))

    def test_subtotal_and_headline_are_checked_independently(self):
        result = scoring.calculate(record((10, 15, 5, 5, 90), reported=15, subtotal="13.5"))
        self.assertEqual(result["score"], "13.5")
        self.assertEqual(result["comparisons"]["subtotal"]["kind"], "exact")
        self.assertEqual(result["comparisons"]["reported"]["difference"], "1.5")
        result = scoring.calculate(record(reported=80, subtotal=79))
        self.assertTrue(result["comparisons"]["subtotal"]["consequential"])
        self.assertTrue(result["reconciliation_required"])
        self.assertIsNone(result["score"])

    def test_rounding_never_overrides_recommendation_boundaries_in_either_direction(self):
        for boundary, before, after in [(65, "Reject", "Major Revisions"),
                                        (80, "Major Revisions", "Minor Revisions"),
                                        (90, "Minor Revisions", "Accept")]:
            just_below = str(Decimal(boundary) - Decimal("0.0001"))
            for actual, printed, band in [(just_below, boundary, before), (boundary, just_below, after)]:
                with self.subTest(actual=actual, printed=printed):
                    result = scoring.calculate(record([actual] * 5, reported=printed))
                    self.assertEqual(result["calculated_score"], str(actual))
                    self.assertEqual(result["band"], band)
                    self.assertTrue(result["reconciliation_required"])
                    self.assertIsNone(result["score"])
                    self.assertEqual(result["state"], "pending")

    def test_confirmed_component_failure_is_preserved_despite_conflict(self):
        for points, exact in [((75, 80, 80, 80, 80), "78.25"), ((80, 79, 80, 80, 80), "79.75")]:
            result = scoring.calculate(record(points, reported=80), minimum=80)
            self.assertTrue(result["reconciliation_required"])
            self.assertEqual(result["calculated_score"], exact)
            self.assertTrue(result["below_minimum"])
            self.assertEqual(result["state"], "failed")
            self.assertIsNone(result["score"])
        self.assertEqual(scoring.calculate(record(reported=80), minimum=80)["score"], "80")
        self.assertEqual(scoring.calculate(record(), minimum=90)["state"], "failed")

    def test_only_applicable_thresholds_change_the_result(self):
        review = record(["94.99"] * 5, reported=95)
        self.assertEqual(scoring.calculate(review)["score"], "94.99")
        result = scoring.calculate(review, minimum=95)
        self.assertTrue(result["reconciliation_required"])
        self.assertEqual(result["state"], "failed")
        for printed in (82, 83):
            result = scoring.calculate(record(["82.5"] * 5, reported=printed))
            self.assertEqual(result["comparisons"]["reported"]["kind"], "rounded")
            self.assertTrue(result["warnings"])
            self.assertEqual(result["score"], "82.5")

    def test_status_is_independent_of_arithmetic(self):
        for status in ("provisional", "pending", "failed", "stale"):
            result = scoring.calculate(record([100] * 5, status=status))
            self.assertEqual(result["state"], status)
            self.assertEqual(result["calculated_score"], "100")
            self.assertIsNone(result["score"])
        self.assertEqual(scoring.calculate(record([], status="failed"))["state"], "failed")


class InputTests(unittest.TestCase):
    def check_ambiguous(self, item):
        result = scoring.calculate(item)
        self.assertTrue(result["reconciliation_required"])
        self.assertEqual(result["state"], "pending")
        self.assertIsNone(result["score"])
        self.assertIsNone(result["calculated_score"])
        self.assertTrue(result["warnings"])

    def test_missing_duplicate_unknown_and_unscored_rows(self):
        rows = record()["dimensions"]
        for invalid in ([], None, {}, rows[1:], rows + [rows[0]], [rows[1]] + rows[1:],
                        [dict(rows[0], id="assumptions")] + rows[1:],
                        [{"id": "identification"}] + rows[1:],
                        [dict(rows[0], weights=35)] + rows[1:]):
            with self.subTest(rows=invalid):
                self.check_ambiguous(record(dimensions=invalid, reported=99))

    def test_wrong_or_partial_weights_even_if_the_total_is_100(self):
        for weights in ((35,), (25, 35, 20, 15, 5), (35, 25, 20, 15, 0), (35, 25, 20, 15, None)):
            item = record()
            for row, weight in zip(item["dimensions"], weights):
                row["weight"] = weight
            self.check_ambiguous(item)

    def test_unsupported_version_or_ambiguous_rubric(self):
        for name in ("status", "rubric_version", "rubric", "dimensions"):
            item = record()
            del item[name]
            self.check_ambiguous(item)
        for invalid in (None, [], record(status=""), record(rubric_version=True), record(rubric_version=2),
                        record(rubric="methods"), record(rubric="methods/structural"),
                        record(reported_score=100)):
            self.check_ambiguous(invalid)

    def test_bad_values_never_become_zero(self):
        for value in (True, False, -1, 101, "100.0001", "NaN", "inf", "", "80/100", "8e1", [], {}):
            with self.subTest(value=value):
                self.check_ambiguous(record([value] * 5))
                self.check_ambiguous(record(reported=value))
                self.check_ambiguous(record(subtotal=value))
        self.check_ambiguous(record([None] * 5))

    def test_cli_rejects_duplicate_json_keys_and_unusable_results(self):
        text = json.dumps(record())
        for raw in ('{', text.replace('"score": 80', '"score": 50, "score": 80', 1),
                    text.replace('"score": 80', '"score": NaN', 1),
                    json.dumps(record([79] * 5, reported=80))):
            run = subprocess.run([sys.executable, "-B", "-m", "framework.referee_scoring"],
                                 cwd=ROOT, input=raw, capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 1)
            self.assertIn("Warning:", run.stderr)
            self.assertTrue(json.loads(run.stdout)["reconciliation_required"])

    def test_shipped_module_and_registry_work_without_the_source_checkout(self):
        files = package.load_release(ROOT)
        required = json.loads(files["framework/distribution.json"]["data"])["required_files"]
        with tempfile.TemporaryDirectory(prefix="scoring test ") as folder:
            for name in ("framework/referee_rubrics.json", "framework/referee_scoring.py"):
                self.assertIn(name, required)
                package.put(Path(folder), name, files[name])
            text = json.dumps(record(reported=81)).replace('"score": 80', '"score": 80.125', 1)
            run = subprocess.run([sys.executable, "-B", "-m", "framework.referee_scoring",
                                  "--minimum", "80"], cwd=folder, input=text, text=True,
                                 capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("arithmetic mismatch", run.stderr)
            self.assertEqual(json.loads(run.stdout)["score"], "80.04375")
