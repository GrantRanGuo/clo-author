"""Calculate one referee's score from named rows without modifying its report.

Run from the project root with python3 -B -m framework.referee_scoring.
Supply one JSON object on stdin, with rubric_version, rubric, status, and a
dimensions array of {id, score} rows. Supply percentage weights on every row
or omit them all. Optional reported and subtotal fields retain the two printed
totals. See referee_rubrics.json for IDs. Use integers or plain decimal strings
in Python. The JSON interface also preserves fractional number literals.

calculated_score is diagnostic. score is withheld if a final calculation is
unavailable, failed or needs reconciliation. A calculation never certifies
readiness, evidence, or the reviewer's recommendation.
"""

import argparse
from decimal import Context, Decimal, localcontext
import json
from pathlib import Path
import re
import sys


REGISTRY = Path(__file__).with_name("referee_rubrics.json")
STATES = ("final", "provisional", "pending", "stale", "failed")


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Duplicate field {name!r}.")
        result[name] = value
    return result


def load_registry():
    """Read the versioned package data and reject malformed rubrics."""
    data = json.loads(REGISTRY.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (not isinstance(data, dict) or type(data.get("version")) is not int
            or data["version"] != 1 or not isinstance(data.get("rubrics"), dict)
            or not data["rubrics"]):
        raise ValueError("Invalid or unsupported referee registry.")
    bands = data.get("bands")
    if (not isinstance(bands, dict) or len(bands) != 4
            or any(type(n) is not int or not 0 <= n <= 100 for n in bands.values())
            or len(set(bands.values())) != 4 or min(bands.values()) != 0):
        raise ValueError("Invalid recommendation bands.")
    for name, dimensions in data["rubrics"].items():
        if not isinstance(dimensions, dict) or len(dimensions) != 5:
            raise ValueError(f"Expected five dimensions in {name}.")
        for key, spec in dimensions.items():
            if (not key or not isinstance(spec, dict) or not isinstance(spec.get("label"), str)
                    or not spec["label"].strip() or type(spec.get("weight")) is not int
                    or spec["weight"] <= 0):
                raise ValueError(f"Invalid dimension {key!r} in {name}.")
        if sum(spec["weight"] for spec in dimensions.values()) != 100:
            raise ValueError(f"Weights in {name} must sum to 100%.")
    return data


def _points(value, field):
    if type(value) in (int, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", str(value)):
        number = Decimal(value)
        if number <= 100:
            return number
    raise ValueError(f"Expected a decimal from 0 to 100 for {field}.")


def _text(number):
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _read_rows(rows, rubric):
    if not isinstance(rows, list):
        raise ValueError("Expected an array of dimension rows.")
    scores = {}
    supplied = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "weight", "score"}:
            raise ValueError("Invalid dimension row. Use id, score and optional weight.")
        key = row.get("id")
        if not isinstance(key, str) or key not in rubric:
            raise ValueError(f"Unknown dimension {key!r}.")
        if key in scores:
            raise ValueError(f"Duplicate dimension {key!r}.")
        scores[key] = _points(row.get("score"), key)
        if "weight" in row:
            supplied += 1
            if _points(row["weight"], key + " weight") != rubric[key]["weight"]:
                raise ValueError(f"Incorrect weight for {key}. Expected {rubric[key]['weight']}%.")
    missing = sorted(rubric.keys() - scores.keys())
    if missing:
        raise ValueError("Missing dimensions " + ", ".join(missing) + ".")
    if supplied and supplied != len(rubric):
        raise ValueError("Only some rows supplied weights. Verify the complete rubric.")
    return scores


def _band(score, bands):
    return max((lower, label) for label, lower in bands.items() if score >= lower)[1]


def _compare(result, totals, exact, bands, minimum):
    """Rounding is descriptive. Even a half-point tie can cross a boundary."""
    for field, value in totals.items():
        difference = value - exact
        kind = "exact"
        if difference:
            rounded = value == value.to_integral_value() and abs(difference) <= Decimal("0.5")
            kind = "rounded" if rounded else "mismatch"
            result["warnings"].append(
                f"{field.capitalize()} {_text(value)} differs from calculated {_text(exact)} "
                f"({'compatible with whole-number rounding' if rounded else 'arithmetic mismatch'}).")
        changed = _band(value, bands) != result["band"]
        if minimum is not None and (value < minimum) != (exact < minimum):
            changed = True
        if changed:
            result["reconciliation_required"] = True
            result["warnings"].append(
                f"Reconcile {field} before use. A recommendation band or score threshold changed.")
        result["comparisons"][field] = {
            "value": _text(value), "difference": _text(difference),
            "kind": kind, "consequential": changed,
        }


def _result(error=None, state="pending"):
    return {"state": state, "score": None, "calculated_score": None, "band": None,
            "reconciliation_required": error is not None, "warnings": [error] if error else [],
            "comparisons": {}, "dimensions": [], "below_minimum": None}


def calculate(record, *, minimum=None):
    """Return a JSON-compatible calculation. The caller can supply a component floor.

    Use status final only for a complete review, failed for a known blocker,
    and provisional, pending or stale for the other review states. The caller
    supplies this status independently of the numeric score.
    """
    if not isinstance(record, dict):
        return _result("Expected one referee record.")
    status = record.get("status")
    try:
        if set(record) - {"rubric_version", "rubric", "status", "dimensions", "reported", "subtotal"}:
            raise ValueError("Unexpected field in referee record.")
        if status not in STATES:
            raise ValueError("Missing or unknown review status.")
        registry = load_registry()
        version = record.get("rubric_version")
        if type(version) is not int or version != registry["version"]:
            raise ValueError("Missing or unsupported rubric version.")
        name = record.get("rubric")
        if not isinstance(name, str) or name not in registry["rubrics"]:
            raise ValueError(f"Unknown rubric {name!r}. Specify the paper type for methods.")
        rubric = registry["rubrics"][name]
        scores = _read_rows(record.get("dimensions"), rubric)
        totals = {k: _points(record[k], k) for k in ("reported", "subtotal")
                  if record.get(k) is not None}
        if minimum is not None:
            minimum = _points(minimum, "minimum")
    except (OSError, ValueError) as error:
        return _result(str(error), status if status in ("failed", "stale") else "pending")

    result = _result()
    result.update(rubric=name, rubric_version=version)
    # Allow for all fractional digits, two percentage places and the integer
    # part. Isolate calculations from a caller's ambient Decimal precision.
    precision = max(-v.as_tuple().exponent for v in (*scores.values(), *totals.values())) + 8
    with localcontext(Context(prec=precision)):
        exact = Decimal(0)
        for key, spec in rubric.items():
            contribution = scores[key] * spec["weight"] / 100
            exact += contribution
            result["dimensions"].append({"id": key, "weight": spec["weight"],
                                         "score": _text(scores[key]), "contribution": _text(contribution)})
        result["calculated_score"] = _text(exact)
        result["band"] = _band(exact, registry["bands"])
        if minimum is not None:
            result["below_minimum"] = exact < minimum
        _compare(result, totals, exact, registry["bands"], minimum)

    if status != "final":
        result["state"] = status
        result["warnings"].append(f"Review status is {status}. Final score withheld.")
    elif result["below_minimum"]:
        result["state"] = "failed"
        result["warnings"].append(f"Calculated score is below the supplied minimum {_text(minimum)}.")
    elif not result["reconciliation_required"]:
        result.update(state="calculated", score=result["calculated_score"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minimum", help="Optional individual score threshold")
    args = parser.parse_args()
    try:
        record = json.load(sys.stdin, object_pairs_hook=_unique, parse_float=str)
    except ValueError as error:
        result = _result(str(error))
    else:
        result = calculate(record, minimum=args.minimum)
    for warning in result["warnings"]:
        print(f"Warning: {warning}", file=sys.stderr)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["state"] == "calculated" else 1


if __name__ == "__main__":
    sys.exit(main())
