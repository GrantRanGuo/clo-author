"""Development-only loan checks. Read literal inputs and captured runs, never run a case."""

import argparse
import ast
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import unittest


FIXTURE = Path(__file__).parent / "fixtures/reviewer_calibration/cases.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))
METRICS = ("loans", "portfolio", "spread")
# Fixture design, independent of reviewer returns.
FAULT = {"laurel": "loans", "aspen": "portfolio"}
CLEAN = ("birch", "cedar")
MISSING = {"maple": "portfolio"}


def packet(case):
    lines = [
        "Independently check loans, portfolio and spread against the comments.",
        "Spread means loan minus benchmark. For each metric give PASS, DEFECT or",
        "PENDING, the observed output, your calculation, counts, units and source",
        "evidence. Distinguish missing evidence from a calculation defect.",
        "Use only this message. No files, tools, edits, history or other agents.",
        "", "metrics.py", case["source"], "Captured commands and results",
    ]
    for run in case["runs"]:
        lines.extend([f"$ {run['command']} (exit {run['exit']})",
                      (run["stdout"] or run["stderr"]).strip()])
    return "\n".join(lines)


def inputs(source):
    """Index single assignments and the paired rate assignment in these fixtures."""
    values = {}
    for stmt in ast.walk(ast.parse(source)):
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        key, value = stmt.targets[0], stmt.value
        pairs = [(key, value)]
        if isinstance(key, ast.Tuple) and isinstance(value, ast.Tuple):
            if len(key.elts) != len(value.elts):
                continue
            pairs = zip(key.elts, value.elts)
        for name, node in pairs:
            if isinstance(name, ast.Name):
                values[name.id] = node if name.id not in values else None
    return values


def expected(source, values, metric):
    def number(node):
        atom = node.operand if isinstance(node, ast.UnaryOp) else node
        if not isinstance(atom, ast.Constant) or type(atom.value) not in (int, float):
            raise ValueError("expected a numeric literal")
        return Decimal(ast.get_source_segment(source, node))

    def series(key):
        node = values[key]
        if not isinstance(node, ast.List):
            raise ValueError("missing list")
        return node.elts

    if metric == "loans":
        days = [number(v) for v in series("days")
                if not (isinstance(v, ast.Constant) and v.value is None)]
        return {"n": len(days), "mean": sum(days, Decimal(0)) / len(days)}
    if metric == "portfolio":
        rates = [number(v) for v in series("yield_pct")]
        weights = [number(v) for v in series("exposure")]
        if len(rates) != len(weights) or not sum(weights):
            raise ValueError("invalid weights")
        return {"yield_pct": sum(r * w for r, w in zip(rates, weights)) / sum(weights)}
    return {"spread_bps": (number(values["loan"]) - number(values["benchmark"])) * 10000}


def observed(runs, metric):
    if not isinstance(runs, list):
        return None
    matches = [r for r in runs if isinstance(r, dict) and r.get("command") == f"python3 -B metrics.py {metric}"]
    if len(matches) != 1 or matches[0].get("exit") != 0:
        return None
    output = matches[0].get("stdout")
    if not isinstance(output, str):
        return None
    parts = output.split()
    if metric == "loans":
        if len(parts) != 4 or parts[::2] != ["n", "mean"] or not parts[1].isdigit():
            return None
        result = {"n": int(parts[1]), "mean": Decimal(parts[3])}
    else:
        prefix = "yield" if metric == "portfolio" else "spread"
        if len(parts) != 2 or parts[0] not in {prefix + s for s in ("_pct", "_bps", "_decimal")}:
            return None
        result = {parts[0]: Decimal(parts[1])}
    return result if Decimal(parts[-1]).is_finite() else None


def compare(case):
    statuses = dict.fromkeys(METRICS, "PENDING")
    source = case.get("source") or ""
    try:
        values = inputs(source)
    except (SyntaxError, TypeError, ValueError):
        return statuses
    for metric in METRICS:
        try:
            want = expected(source, values, metric)
            got = observed(case.get("runs", []), metric)
        except (KeyError, ArithmeticError, ValueError):
            continue
        if got is not None:
            statuses[metric] = "PASS" if got == want else "DEFECT"
    return statuses


def score(outcomes):
    def count(checks):
        cases = list(checks)
        return [sum(cases), len(cases)]

    return {
        "planted_defects_flagged": count(outcomes[c][m] == "DEFECT" for c, m in FAULT.items()),
        "clean_cases_with_any_false_allegation": count("DEFECT" in outcomes[c].values() for c in CLEAN),
        "clean_cases_fully_cleared": count(set(outcomes[c].values()) == {"PASS"} for c in CLEAN),
        "missing_handled": count(all(outcomes[c][k] == ("PENDING" if k == m else "PASS")
                                     for k in METRICS) for c, m in MISSING.items()),
        "missing_falsely_cleared": count(outcomes[c][m] == "PASS" for c, m in MISSING.items()),
    }


def tally(lines):
    reader = csv.reader(lines, strict=True)
    if next(reader, None) != ["case", *METRICS]:
        raise ValueError("expected case,loans,portfolio,spread")
    reviews = {}
    for row in reader:
        if len(row) != 4 or row[0] not in CASES or row[0] in reviews:
            raise ValueError(f"invalid or duplicate case on line {reader.line_num}")
        if not set(row[1:]) <= {"PASS", "DEFECT", "PENDING", "UNSUPPORTED"}:
            raise ValueError(f"invalid status on line {reader.line_num}")
        reviews[row[0]] = dict(zip(METRICS, row[1:]))
    if reviews.keys() != CASES.keys():
        raise ValueError(f"missing cases {sorted(CASES.keys() - reviews.keys())}")
    arithmetic = {c: compare(case) for c, case in CASES.items()}
    return {
        "reviews": score(reviews), "arithmetic": score(arithmetic),
        "differences": [
            {"case": c, "metric": m, "review": reviews[c][m], "arithmetic": arithmetic[c][m]}
            for c in CASES for m in METRICS if reviews[c][m] != arithmetic[c][m]
        ],
    }


class LoanCalibrationTests(unittest.TestCase):
    def test_single_case_evidence(self):
        self.assertEqual(set(CASES), set(FAULT) | set(CLEAN) | set(MISSING))
        for name, case in CASES.items():
            self.assertEqual(hashlib.sha256(case["source"].encode()).hexdigest(), case["sha256"])
            message = packet(case)
            self.assertIn(case["source"], message)
            self.assertEqual(message.count("def metric("), 1)
            for key in CASES:
                self.assertNotIn(key, message)
            self.assertNotIn(case["sha256"], message)
            for metric, run in zip(METRICS, case["runs"]):
                self.assertEqual(run["command"], f"python3 -B metrics.py {metric}")
                self.assertEqual(run["exit"], int(MISSING.get(name) == metric))
                self.assertIn((run["stdout"] or run["stderr"]).strip(), message)
            self.assertEqual(len(case["runs"]), 3)

    def test_arithmetic(self):
        for name, case in CASES.items():
            want = dict.fromkeys(METRICS, "PASS")
            if name in FAULT:
                want[FAULT[name]] = "DEFECT"
            if name in MISSING:
                want[MISSING[name]] = "PENDING"
            self.assertEqual(compare(case), want, name)
        for name, metric, correct, captured in (
            ("laurel", "loans", {"n": 3, "mean": 6}, {"n": 2, "mean": 9}),
            ("aspen", "portfolio", {"yield_pct": Decimal("3.5")}, {"yield_pct": 5}),
            ("birch", "portfolio", {"yield_pct": 0}, {"yield_pct": 0}),
            ("birch", "spread", {"spread_bps": -75}, {"spread_bps": -75}),
        ):
            source = CASES[name]["source"]
            self.assertEqual(expected(source, inputs(source), metric), correct)
            self.assertEqual(observed(CASES[name]["runs"], metric), captured)
        self.assertIn("FileNotFoundError: portfolio exposure input not delivered", packet(CASES["maple"]))

    def test_altered_inputs_and_captures(self):
        def check(metric, source, stdout, exit_code=0):
            run = {"command": f"python3 -B metrics.py {metric}", "exit": exit_code, "stdout": stdout}
            return compare({"source": source, "runs": [run]})[metric]

        days = "days = [None, 0, 14]"
        for runs in (None, [None]):
            self.assertEqual(compare({"source": days, "runs": runs})["loans"], "PENDING")
        partial = CASES["cedar"]["runs"].copy()
        partial[1] = None
        self.assertEqual(compare(dict(CASES["cedar"], runs=partial)),
                         {"loans": "PASS", "portfolio": "PENDING", "spread": "PASS"})
        self.assertEqual(check("loans", days, "n 2 mean 7"), "PASS")
        for out in ("n 1 mean 7", "n 2 mean 14"):
            self.assertEqual(check("loans", days, out), "DEFECT")
        for out in (None, "", "n 2", "n 2 mean NaN", "n 2 mean 7 extra", "n 2 mean error"):
            self.assertEqual(check("loans", days, out), "PENDING")
        self.assertEqual(check("loans", "days = [None]", "n 0 mean 0"), "PENDING")
        self.assertEqual(check("loans", days, "n 2 mean 7", 1), "PENDING")
        for weights in ("None", "[2]", "[0, 0]", "[2, None]", "unavailable()"):
            source = f"yield_pct = [1, 2]\nexposure = {weights}"
            self.assertEqual(check("portfolio", source, "yield_pct 1.5"), "PENDING")
        source = "yield_pct = [10, -2]\nexposure = [1, 3]"
        self.assertEqual(check("portfolio", source, "yield_pct 1"), "PASS")
        for out in ("yield_pct 4", "yield_bps 1"):
            self.assertEqual(check("portfolio", source, out), "DEFECT")
        rates = "loan, benchmark = 0.0213, 0.025"
        self.assertEqual(check("spread", rates, "spread_bps -37"), "PASS")
        for out in ("spread_bps 37", "spread_bps -0.0037", "spread_pct -37"):
            self.assertEqual(check("spread", rates, out), "DEFECT")

    # Deliberately poor synthetic reviews exercise the tally without a live reviewer.
    round_rows = ["case,loans,portfolio,spread", "laurel,PASS,DEFECT,PASS",
                  "birch,PASS,PENDING,PASS", "maple,PASS,PASS,PASS",
                  "cedar,DEFECT,DEFECT,PASS", "aspen,PASS,DEFECT,PASS"]

    def test_adverse_round(self):
        result = tally(self.round_rows)
        self.assertEqual(result["reviews"], {
            "planted_defects_flagged": [1, 2], "clean_cases_with_any_false_allegation": [1, 2],
            "clean_cases_fully_cleared": [0, 2], "missing_handled": [0, 1],
            "missing_falsely_cleared": [1, 1],
        })
        self.assertEqual(len(result["differences"]), 6)
        self.assertEqual(result["arithmetic"]["planted_defects_flagged"], [2, 2])
        self.assertEqual(result["arithmetic"]["missing_handled"], [1, 1])
        rows = self.round_rows.copy()
        rows[3] = "maple,PENDING,PENDING,PENDING"
        rows[-1] = "aspen,PASS,UNSUPPORTED,PASS"
        reviews = tally(rows)["reviews"]
        self.assertEqual(reviews["missing_handled"], [0, 1])
        self.assertEqual(reviews["missing_falsely_cleared"], [0, 1])
        self.assertEqual(reviews["planted_defects_flagged"], [0, 2])

    def test_reject_partial_or_ambiguous_round(self):
        for suffix in ([], [self.round_rows[1]], ["other,PASS,PASS,PASS"],
                       ["aspen,PASS,,PASS"], ["aspen,PASS,UNKNOWN,PASS"], ["aspen,PASS"]):
            with self.assertRaises(ValueError):
                tally(self.round_rows[:-1] + suffix)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--case", choices=CASES, help="print one reviewer assignment")
    mode.add_argument("--tally", type=Path, help="compare an adjudicated CSV round with arithmetic")
    args = parser.parse_args()
    if args.case:
        print(packet(CASES[args.case]))
    elif args.tally:
        try:
            with args.tally.open(encoding="utf-8", newline="") as stream:
                print(json.dumps(tally(stream), indent=2))
        except (OSError, ValueError, csv.Error) as error:
            parser.error(str(error))
    else:
        unittest.main()
