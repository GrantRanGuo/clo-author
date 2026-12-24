"""Check a saved research scorecard and its referee and submission verification reports.

Run from the project root with python3 -B -m framework.quality_gate.
The CLI, dashboard and detail page share one calculation. A pass describes
the checked revision. It cannot establish review independence or authorization.
"""

import argparse
from decimal import Decimal, localcontext, Context
from fractions import Fraction
import hashlib
import json
import re
import sys

from .referee_reports import read_referee
from .referee_scoring import load_registry
from .review_records import gate_field, report_lines, review_state, table_cells
from .verification_report import REFERENCE_DIRS, evidence_bytes, inspect_report, justified_exclusion


def parse_quality_gate(text, overall_score=None, *, root=None):
    """Read explicit decisions and Markdown rows in declared column order."""
    encoding_error = "\ufffd" in text
    # Include list-form metadata and secondary decisions in conflict detection.
    lines = [re.sub(r"^(?:(?:[-+*•]|\d+[.)])\s+)+", "", line) for line in report_lines(text)]
    text = "\n".join(lines)
    requested = gate_field(text, "Gate requested").lower()
    aggregate = gate_field(text, "Weighted Aggregate")
    aggregate = aggregate or (str(overall_score) if overall_score is not None else "")
    overall, provisional = compatibility_score(aggregate)
    finality = gate_field(text, "Score status", conflict="conflicting").lower()
    recorded = gate_field(text, "Gate Result")
    gate = {"overall": overall, "aggregate_text": aggregate,
            "result": review_state(recorded), "recorded_result": recorded,
            "version": gate_field(text, "Record version", conflict="conflicting"), "scope": gate_field(text, "Scope"),
            "revision": gate_field(text, "Artifact / revision"), "score_status": finality,
            "provisional": provisional or bool(finality and finality != "final"),
            "paper_title": gate_field(text, "Paper"), "paper_type": gate_field(text, "Paper type"),
            "round": gate_field(text, "Review round"),
            "components": [], "blocking": [], "decisions": {}, "blocking_declared": False,
            "encoding_error": encoding_error,
            "requested": requested if requested in {"commit", "pr", "submission"} else None}
    columns = []
    blocking_level = 0
    for line in lines:
        line = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        if heading and re.match(r"blocking\b", heading[2], re.I):
            blocking_level = len(heading[1])
            line = heading[2].partition(":")[2].strip()
            heading = None
        if blocking_level and ((heading and len(heading[1]) <= blocking_level) or line == "---"):
            blocking_level = 0
        if blocking_level:
            detail = line.strip("# -*\t")
            if detail:
                if detail.lower().rstrip(".") in {"none", "no blocking issues", "no blocking components"}:
                    gate["blocking_declared"] = True
                elif detail.lower().rstrip(".") != "n/a":
                    gate["blocking"].append(detail)

        decision = re.match(r"^(Commit|PR|Submission)\s+gate\b[^:]*:\s*(.*)$", line.strip("#* "), re.I)
        if decision:
            key = decision[1].lower()
            value = review_state(re.split(r"\s+(?:--|—|–)\s+", decision[2], maxsplit=1)[0])
            earlier = gate["decisions"].get(key, value)
            gate["decisions"][key] = value if earlier == value else "UNKNOWN"
        if not line.startswith("|"):
            columns = []
            continue
        cells = table_cells(line)
        labels = [c.lower() for c in cells]
        if "gate" in labels and ("decision" in labels or "result" in labels or "status" in labels):
            columns = labels
            continue
        if ("component" in labels or "applicable check" in labels) and ("status" in labels or "state" in labels):
            columns = labels
            continue
        if not columns or all(re.fullmatch(r"[-: ]*", c) for c in cells):
            continue
        row = dict(zip(columns, cells))
        decision_keys = {"decision", "result", "status"} if "gate" in columns else {"status", "state"}
        malformed = (len(cells) != len(columns) or len(columns) != len(set(columns))
                     or len(decision_keys.intersection(columns)) != 1)
        if "gate" in columns:
            key = row.get("gate", "").lower().removesuffix(" gate").strip()
            if key in {"commit", "pr", "submission"}:
                verdict = review_state(row.get("decision") or row.get("result") or row.get("status"))
                if malformed or gate["decisions"].get(key, verdict) != verdict:
                    verdict = "UNKNOWN"
                gate["decisions"][key] = verdict
            continue
        if malformed or {"agent", "reviewer"} <= set(columns):
            row["status"] = "UNKNOWN"
        weight = row.get("weight", "").removesuffix("%").strip()
        points, provisional = compatibility_score(row.get("score", ""))
        finality = row.get("score status", "").lower()
        gate["components"].append({
            "name": row.get("component") or row.get("applicable check") or "Unnamed check",
            "check": row.get("applicable check", ""), "revision": row.get("artifact / revision", ""),
            "weight": compatibility_score(weight)[0], "agent": row.get("agent") or row.get("reviewer", ""),
            "score_text": row.get("score", ""), "weight_text": weight,
            "score": points, "status": review_state(row.get("status") or row.get("state")),
            "provisional": provisional or bool((gate["version"] or finality) and finality != "final"),
            "scored": "score" in columns, "reason": row.get("reason", ""),
            "evidence": row.get("evidence", ""), "verdict": row.get("verdict", ""),
        })
    # A pair of exclusions alone cannot turn an empirical submission into a proof.
    excluded = {component(r) for r in gate["components"]
                if r["status"] == "NOT APPLICABLE" and justified_exclusion(r["reason"])}
    computational = gate["paper_type"] != "theory-only" or not {"code", "data"}.issubset(excluded)
    for row in gate["components"]:
        role = REFEREES.get(component(row))
        if role and row["status"] != "NOT APPLICABLE":
            digest = gate_field(text, role + " report SHA-256")
            row["referee"] = check_referee(root, gate, row, role, digest)
        if component(row) == "replication / verification" and gate["requested"] == "submission":
            digest = gate_field(text, "Verification report SHA-256")
            row["verification"] = inspect_report(root, row["evidence"], gate["revision"],
                                                 computational=computational, expected=digest)
    gate["assessment"] = assess_gate(gate)
    return gate


# Full submission policy in framework/rules/quality.md. Other gates cover the declared work.
SUBMISSION_WEIGHTS = {
    "literature": 10, "data": 10, "identification / strategy": 25, "formal theory": 20,
    "code": 15, "domain review": 12.5, "methods review": 12.5, "manuscript": 10,
    "replication / verification": 5,
}
COMPONENT_ALIASES = {"verification": "replication / verification", "replication": "replication / verification",
                     "domain": "domain review", "methods": "methods review", "theory": "formal theory",
                     "strategy": "identification / strategy", "identification": "identification / strategy"}
STRATEGY_SCORES = {"SOUND": 100, "MINOR ISSUES": 90, "MAJOR ISSUES": 70, "CRITICAL ERRORS": 0}
REQUIRED_SUBMISSION = {"literature", "identification / strategy", "domain review", "methods review",
                       "manuscript", "replication / verification"}


def supplied(value):
    text = str(value or "").strip()
    if not text or text in {"-", "—"} or (text.startswith("[") and text.endswith("]")):
        return False
    return not re.match(r"^(?:none|n/a|pending|unknown|unrated|tbd|missing|unavailable|incomplete|"
                        r"not (?:reviewed|checked|verified|reported|available|performed|provided)|"
                        r"no (?:verification|evidence|report|review|log))\b", text, re.I)


REFEREES = {"domain review": "domain", "methods review": "methods"}
THRESHOLDS = {"commit": 80, "pr": 90, "submission": 95}


def component(row):
    name = " ".join(row["name"].casefold().split())
    role = re.fullmatch(r"(?:clo[-_ ])?(domain|methods)[-_ ](?:referee|review)", name)
    if role:
        return role[1] + " review"
    return COMPONENT_ALIASES.get(name, name)


def number(raw):
    """Read the original decimal, never the compatibility float from the page."""
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*(?:/\s*100)?", str(raw).strip())
    if match and Decimal(match[1]) <= 100:
        return Fraction(Decimal(match[1]))
    return None


def compatibility_score(raw):
    """Omit historical numeric fields when float conversion loses precision."""
    provisional = bool(re.search(r"\bprovisional\b", raw, re.I))
    exact = number(re.sub(r"(?i)\s*\(?\bprovisional\b\)?$", "", raw).strip())
    if exact is None or number(str(float(exact))) != exact:
        return None, provisional
    return float(exact), provisional


def display(value):
    """Keep a nonterminating normalized aggregate as an exact ratio."""
    with localcontext(Context(prec=value.denominator.bit_length() + 4)):
        decimal = Decimal(value.numerator) / value.denominator
    return format(decimal, "f") if decimal == value else str(value)


def check_referee(root, gate, row, role, digest):
    """Keep the report's own audit separate from eligibility for this scorecard."""
    check = {"role": role, "expected_sha256": digest, "state": "PENDING",
             "score": None, "warnings": [], "reconciliation_required": True}
    warnings = check["warnings"]
    try:
        raw = evidence_bytes(root, row["evidence"])
        check["sha256"] = hashlib.sha256(raw).hexdigest()
        record = read_referee(raw.decode("utf-8"), role)
    except (OSError, ValueError) as exc:
        warnings.append(f"Cannot verify the cited {role} report. {exc}")
        return check

    audit = record["score_audit"]
    check.update(audit=audit, paper=record["paper"], assignment=record["assignment"])
    # Keep the complete source warnings in audit. Summarize boundary
    # conflicts once here across headline, subtotal and copied component.
    warnings.extend(message for message in audit["warnings"]
                    if not message.startswith(("Reconcile reported ", "Reconcile subtotal ")))
    crossing = any(c["consequential"] for c in audit["comparisons"].values())
    issues = []
    if audit["format"] != "v1" or gate["version"] not in ("1", "2"):
        issues.append("Use a version 1 referee report and supported readiness record for a final score.")
    if not re.fullmatch("[0-9a-fA-F]{64}", digest):
        issues.append("Missing or ambiguous report SHA-256 from the editorial handoff.")
    elif check["sha256"] != digest.lower():
        check["state"] = "STALE"
        issues.append("The cited report changed since handoff. Verify the current file.")
    if (not supplied(gate["revision"]) or gate["revision"] != row["revision"]
            or audit["revision"] != gate["revision"]):
        issues.append("Report, component and scorecard must share the reviewed revision.")
    if not supplied(gate["paper_type"]) or audit["paper_type"] != gate["paper_type"]:
        issues.append("Verify the assigned paper type and rubric.")
    title = " ".join(gate["paper_title"].casefold().split())
    if not supplied(title) or title != " ".join(record["paper"].casefold().split()):
        issues.append("Verify the paper title against the assignment.")
    # A remediation check may explicitly discuss first-round issues in its scope.
    first = re.match(r"(?:first[- ]round|round (?:1|one)|R1|initial review)\b", record["mode"], re.I)
    assigned = "remediation" if audit["remediation"] else "first" if first else None
    if gate["round"] != assigned:
        issues.append("Verify the review round against the assignment.")
    if row["agent"].casefold().removeprefix("clo-") != role + "-referee":
        issues.append("The reviewer must identify the assigned referee role.")
    if row["verdict"].casefold() != audit["recommendation"].casefold():
        issues.append("Preserve the original referee recommendation in the verdict column.")
    incomplete = (not audit["checks_complete"] or audit["save_status"] or audit["score"] is None
                  or audit["reconciliation_required"] or audit["reported_status"] != "final")
    if audit["state"] in ("failed", "stale"):
        check["state"] = "BLOCKED" if audit["state"] == "failed" else "STALE"

    recorded = number(row["score_text"])
    exact = number(audit["calculated_score"])
    if recorded is None:
        issues.append("Missing or invalid scorecard component.")
    elif exact is not None and recorded != exact:
        warnings.append(f"Scorecard {display(recorded)} differs from calculated {display(exact)}.")
        boundaries = load_registry()["bands"].values()
        if any((recorded < limit) != (exact < limit) for limit in boundaries):
            crossing = True
    if crossing:
        issues.append("Reconcile the totals with the referee. The discrepancy changes a recommendation band or threshold.")
    if incomplete and not (issues or warnings):
        issues.append("The source cannot supply a complete, final referee score.")
    warnings.extend(issues)
    if not issues and not incomplete:
        check.update(state="MATCHED", score=audit["score"], reconciliation_required=False)
    return check


def _submission_totals(entries, score, assessment, hold):
    """Recompute with rational weights. Never drop an unresolved component."""
    if not entries or any(recorded is None for _, _, recorded, _ in entries):
        return
    minimum = THRESHOLDS["submission"]
    weights = sum(weight for weight, _, _, _ in entries)
    copied = sum(weight * recorded for weight, _, recorded, _ in entries) / weights
    if copied < minimum:
        hold("BLOCKED", "The recorded components average below 95.")
    if any(points is None for _, points, _, _ in entries):
        return

    weighted = lowest = highest = Fraction(0)
    for weight, points, recorded, comparisons in entries:
        weighted += weight * points
        # Printed totals, copied values and their corrections may together
        # straddle 95 even when each correction stays in the same band.
        alternatives = [points, recorded] + [number(t["value"]) for t in comparisons.values()]
        lowest += weight * min(alternatives)
        highest += weight * max(alternatives)
    exact = weighted / weights
    assessment["calculated_aggregate"] = display(exact)
    if exact < minimum:
        hold("BLOCKED", "The recalculated submission aggregate is below 95.")
    if lowest < minimum * weights <= highest:
        assessment["reconciliation_required"] = True
        hold("PENDING", f"Reconcile the component totals. They imply aggregates from "
                        f"{display(lowest / weights)} to {display(highest / weights)}, crossing 95.")
    elif score is not None and (score < minimum) != (exact < minimum):
        assessment["reconciliation_required"] = True
        hold("PENDING", "Reconcile the aggregate. The discrepancy changes whether it reaches 95.")
    if score is not None and score != exact:
        assessment["warnings"].append(f"Reported aggregate {display(score)} differs from calculated {display(exact)}.")
        if min(abs(score - exact), abs(score - copied)) > Fraction(1, 2):
            assessment["reconciliation_required"] = True
            hold("UNKNOWN", "Reconcile the unexplained aggregate difference.")


def assess_gate(gate, requested=None):
    """Evaluate the saved evidence snapshot, including explicit secondary decisions."""
    requested = requested or gate.get("requested")
    rows = gate.get("components", [])
    result = review_state(gate.get("result"))
    warnings = []
    assessment = {"warnings": warnings, "reconciliation_required": False, "calculated_aggregate": None}
    holds = set()

    def hold(state, reason):
        holds.add(state)
        warnings.append(reason)

    if result != "PASSED":
        hold(result if result != "NOT APPLICABLE" else "UNKNOWN", "The recorded result does not pass.")
    if requested not in THRESHOLDS or gate.get("requested") not in THRESHOLDS:
        hold("UNKNOWN", "Specify the requested gate.")
    decision = gate.get("decisions", {}).get(requested, result)
    if decision != "PASSED" and decision != result:
        hold(decision if decision != "NOT APPLICABLE" else "UNKNOWN", "The requested decision does not pass.")
    if gate.get("encoding_error"):
        hold("UNKNOWN", "Check the source encoding of the scorecard.")
    if gate.get("blocking"):
        hold("BLOCKED", "The record lists blocking issues.")
    elif gate.get("version") and any("referee" in row for row in rows) and not gate.get("blocking_declared"):
        hold("PENDING", "Complete the blocking issues section of the readiness record.")
    score = number(gate.get("aggregate_text", gate.get("overall")))
    if score is None:
        incomplete = result == "PENDING" or any(row["status"] == "PENDING" for row in rows)
        hold("PENDING" if incomplete else "UNKNOWN", "Missing or invalid weighted aggregate.")
    elif score < THRESHOLDS.get(requested, 0):
        hold("BLOCKED", "The recorded aggregate is below the requested threshold.")
    if gate.get("version") not in ("", "1", "2", None):
        hold("UNKNOWN", "Unknown or conflicting record version.")
    if requested == "submission" and gate.get("version") != "2":
        hold("PENDING", "Preserve the historical record. Current submission readiness requires "
                        "a version 2 scorecard linked to the verification report.")
    if gate.get("provisional") or (gate.get("version") and (
            not supplied(gate["scope"]) or not supplied(gate["revision"]) or gate["score_status"] != "final")):
        hold("PENDING", "Verify scope, revision and finality.")
    if not rows:
        hold("UNKNOWN", "Missing component table.")

    floor = 90 if requested == "pr" else 80
    seen, assessed = set(), set()
    entries = []
    complete = True
    for row in rows:
        name = component(row)
        status = review_state(row["status"])
        role = re.search(r"\b(domain|methods)[-_\s]+referee\b", row.get("agent", ""), re.I)
        if role and name != role[1].lower() + " review":
            hold("UNKNOWN", f"Referee and component identity disagree for {name}.")
        if name in seen:
            hold("UNKNOWN", f"Duplicate component {name}.")
            complete = False
        seen.add(name)
        if status == "NOT APPLICABLE":
            reason = row.get("reason")
            if (not supplied(reason) or name == "replication / verification"
                    or (requested == "submission" and name in REQUIRED_SUBMISSION)
                    or (requested == "submission" and not justified_exclusion(reason))
                    or re.search(r"\b(?:unavailable|missing|pending|no (?:report|review|data access))\b", reason, re.I)):
                hold("UNKNOWN", f"Invalid exclusion for {name}.")
                complete = False
            continue
        assessed.add(name)
        if status != "PASSED":
            hold("BLOCKED" if status == "FAILED" else status, f"{name} has state {status}.")
        verdict = row.get("verdict", "").upper()
        verdict_state = review_state(verdict)
        if verdict_state in {"FAILED", "BLOCKED"} or verdict in {"CRITICAL ERRORS", "MAJOR ISSUES"}:
            hold("BLOCKED", f"Blocking verdict for {name}.")
        elif verdict_state == "STALE":
            hold("STALE", f"Stale verdict for {name}.")
        elif verdict_state in {"PENDING", "NOT APPLICABLE"} or (
                verdict and verdict_state == "UNKNOWN" and name not in REFEREES
                and not (name == "identification / strategy" and verdict in STRATEGY_SCORES)):
            hold("PENDING", f"Unresolved verdict for {name}.")
        if gate.get("version") and (not supplied(verdict) or row["revision"] != gate["revision"]
                                    or not supplied(row["check"])):
            hold("PENDING", f"Verify verdict, revision and applicable checks for {name}.")

        points = recorded = number(row.get("score_text", row.get("score")))
        if name == "identification / strategy" and verdict in STRATEGY_SCORES and points != STRATEGY_SCORES[verdict]:
            hold("BLOCKED", "Strategy score disagrees with the categorical assessment.")
        if points is None or row.get("provisional") or not supplied(row.get("evidence")) or not supplied(row.get("agent")):
            hold("PENDING", f"Incomplete score or evidence for {name}.")
        if name == "replication / verification" and points is not None and points != 100:
            hold("BLOCKED", "All required verification checks must pass.")
        if name == "replication / verification" and requested == "submission":
            verification = row.get("verification", {})
            matched = verification.get("state") == "MATCHED"
            if not matched:
                holds.add(verification.get("state", "PENDING"))
                warnings.extend(verification.get("warnings") or ["Submission report verification is pending."])
            if row.get("agent", "").casefold().removeprefix("clo-") != "verifier" or verdict_state != "PASSED":
                hold("PENDING", "The replication row requires the verifier's own passing verdict.")
                matched = False
            if (not matched or gate.get("version") != "2" or status != "PASSED"
                    or row.get("revision") != gate.get("revision") or row.get("provisional")):
                points = None
        if name in REFEREES:
            check = row.get("referee", {})
            warnings.extend(f"{name.capitalize()} · {message}" for message in check.get("warnings", []))
            if check.get("score") is None:
                holds.add(check.get("state", "PENDING"))
                assessment["reconciliation_required"] = True
            # A diagnostic value can expose a failure, never lift a hold.
            points = number(check.get("audit", {}).get("calculated_score"))
            if check.get("score") is not None and points is not None and recorded is not None and (
                    (points < floor) != (recorded < floor)):
                assessment["reconciliation_required"] = True
                hold("PENDING", f"Reconcile {name} against the {floor} minimum.")
        if any(value is not None and value < floor for value in (points, recorded)):
            hold("BLOCKED", f"{name.capitalize()} is below the {floor} minimum.")
        if requested == "submission":
            weight = SUBMISSION_WEIGHTS.get(name)
            if weight is None or number(row.get("weight_text", row.get("weight"))) != weight:
                hold("UNKNOWN", f"Verify the submission component and weight for {name}.")
                complete = False
            else:
                comparisons = row.get("referee", {}).get("audit", {}).get("comparisons", {})
                entries.append((Fraction(weight), points, recorded, comparisons))

    if "replication / verification" not in assessed or len(assessed) < 2:
        hold("PENDING", "Required verification or applicable reviews are missing.")
    if requested == "submission":
        if seen != set(SUBMISSION_WEIGHTS):
            hold("PENDING", "List every submission component and justify each exclusion.")
        elif complete:
            _submission_totals(entries, score, assessment, hold)
    priority = ("FAILED", "BLOCKED", "STALE", "UNKNOWN", "PENDING")
    assessment["state"] = next((state for state in priority if state in holds), "PASSED")
    return assessment


def gate_status(gate, requested=None):
    return assess_gate(gate, requested)["state"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", help="Project-relative Markdown scorecard under quality_reports/")
    parser.add_argument("--gate", choices=THRESHOLDS, required=True)
    parser.add_argument("--revision", required=True, help="Current reviewed artifact and revision identifier")
    parser.add_argument("--paper-type", help="Assigned paper type for referee checks")
    parser.add_argument("--remediation", action="store_true", help="Expect remediation reviews")
    args = parser.parse_args()
    try:
        raw = evidence_bytes(".", args.record)
        # As in both HTML views, flag any replacement before Markdown filtering.
        # Preserve visible blockers even if another part of the file is corrupt.
        gate = parse_quality_gate(raw.decode("utf-8", errors="replace"), root=".")
    except (OSError, ValueError) as exc:
        print(json.dumps({"result": "PENDING", "warnings": [str(exc)]}))
        print(f"Cannot verify scorecard. {exc}", file=sys.stderr)
        return 1

    assessment = gate["assessment"]
    result = assessment["state"]
    warnings = list(assessment["warnings"])
    if args.gate != gate["requested"]:
        if result not in ("BLOCKED", "FAILED"):
            result = "UNKNOWN"
        warnings.append("The record is for a different gate.")
    if not supplied(args.revision) or args.revision != gate["revision"]:
        if result not in ("BLOCKED", "FAILED"):
            result = "STALE"
        warnings.append("The record does not cover the current revision.")
    if any("referee" in row for row in gate["components"]):
        if args.paper_type != gate["paper_type"] or gate["round"] != ("remediation" if args.remediation else "first"):
            if result == "PASSED":
                result = "PENDING"
            warnings.append("Check the assigned --paper-type and review round.")
    for warning in warnings:
        print(f"Gate warning: {warning}", file=sys.stderr)
    print(json.dumps({"result": result, "warnings": warnings, "recorded_result": gate["recorded_result"],
                      "record_sha256": hashlib.sha256(raw).hexdigest(), "review_record": gate},
                     indent=2, ensure_ascii=False))
    return 0 if result == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
