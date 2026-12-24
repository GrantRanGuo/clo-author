"""Check the structure and identity of a saved submission verification report.

The verifier still examines the original logs and compares reproduced results.
Never execute commands or follow evidence links from inside a report.
"""

import argparse
import hashlib
import json
import re
import sys

from .referee_handoff import read_report_bytes
from .review_records import review_state, table_cells


REFERENCE_DIRS = {"plans", "specs", "templates", "examples", "session_logs", "demo"}
CHECKS = frozenset(str(n) for n in range(1, 11))
UNRESOLVED = re.compile(
    r"\b(?:pending|unavailable|incomplete|unknown|unresolved|unverified|denied|"
    r"blocked|skipped|stale|cannot|could not|not (?:available|performed|run|checked|verified|reviewed|"
    r"provided|supplied|executed|completed|attempted|tested)|no (?:data |file |system )?(?:access|permission|evidence|log)|"
    r"no (?:data(?:\s?sets?)?|inputs?|files?) (?:supplied|provided|available)|"
    r"tbd|todo|placeholder|"
    r"missing (?:report|log|input|data(?:\s?set| access)?|evidence|file)s?)\b", re.I)
FAILURE = re.compile(
    r"\b(?:failed|failure|fail|blocked|mismatch(?:es|ed)?|(?:does|did) not match|"
    r"(?:exit(?: code| status)?|rc)\s*[=:]?\s*-?[1-9]\d*)\b", re.I)


def evidence_bytes(root, path):
    """Read a saved original under the same path policy as the scorecard."""
    if root is None:
        raise ValueError("No project root for evidence verification.")
    folders = {p.casefold() for p in path.split("/")[1:-1]}
    if "quality_reports" in folders or REFERENCE_DIRS.intersection(folders):
        raise ValueError("Examples and reference material cannot supply review evidence.")
    return read_report_bytes(path, root=root)


def _filled(value):
    return (bool(value) and not _unresolved(value)
            and not re.fullmatch(r"\[.*\]|[-—.]+|(?:none|n/a|na|ok|pass(?:ed)?|yes|missing)\.?", value, re.I))


def _findings(value):
    # Guard against explicit contradictions without treating "0 failed checks" as a blocker.
    return re.sub(r"\b(?:no|zero|0)\s+(?:missing|unresolved|failed|pending|blocked|failures?|mismatches)\b",
                  "", value, flags=re.I)


def _unresolved(value):
    return UNRESOLVED.search(_findings(value))


def justified_exclusion(reason):
    return _filled(reason) and not FAILURE.search(_findings(reason))


def inspect_report(root, path, revision, *, computational, expected=None):
    """Return the ten states and byte identity without copying private evidence into HTML."""
    result = {"state": "PENDING", "checks": {}, "warnings": []}
    if expected is not None:
        result["expected_sha256"] = expected
    warnings = result["warnings"]
    try:
        raw = evidence_bytes(root, path)
    except (OSError, ValueError) as error:
        warnings.append(f"Cannot read the verification report. {error}")
        return result
    result["sha256"] = hashlib.sha256(raw).hexdigest()
    if expected is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            warnings.append("Supply the original verification report SHA-256.")
        elif result["sha256"] != expected.lower():
            result["state"] = "STALE"
            warnings.append("The verification report changed after the scorecard was prepared.")

    # Accept only the single report table. Never recover a pass from an example,
    # a quoted report, duplicate metadata or a second document.
    text = raw.decode("utf-8", errors="replace")
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    if ("\ufffd" in text or "\x00" in text or len(lines) < 6
            or lines[:3] != ["# Submission Verification Report", "**Report version:** 1",
                              "**Mode:** submission"]
            or not lines[3].startswith("**Artifact / revision:** ")
            or table_cells(lines[4]) != ["Check", "State", "Evidence", "Reason"]
            or not re.fullmatch(r"\|(?:\s*:?-{3,}:?\s*\|){4}", lines[5])):
        warnings.append("Expected the version 1 submission verification report and check table.")
        return result
    reported = lines[3].partition(":** ")[2].strip()
    result["revision"] = reported
    if not reported or re.fullmatch(r"\[.*\]", reported):
        warnings.append("The verification report needs a specific revision.")
    elif reported != revision:
        result["state"] = "STALE"
        warnings.append("Verification report and scorecard revisions differ.")

    required = {"1", "3", "4"}
    if computational:
        required.update(("2", "8"))
    states = result["checks"]
    for line in lines[6:]:
        cells = table_cells(line)
        if not (line.startswith("|") and line.endswith("|") and len(cells) == 4 and cells[0] in CHECKS):
            warnings.append("Unrecognized verification row or content outside the check table.")
            continue
        key, label, evidence, reason = cells
        state = review_state(label)
        if key in states:
            warnings.append(f"Duplicate verification check {key}.")
        states[key] = state
        if state in {"FAILED", "BLOCKED"} or (
                state == "PASSED" and FAILURE.search(_findings(evidence + " " + reason))):
            result["state"] = "BLOCKED"
            warnings.append(f"Verification check {key} failed.")
        elif state == "NOT APPLICABLE":
            if (key in required or not justified_exclusion(reason)
                    or _unresolved(evidence) or FAILURE.search(_findings(evidence))):
                warnings.append(f"Invalid exclusion for verification check {key}.")
        elif state != "PASSED":
            if state == "STALE" and result["state"] != "BLOCKED":
                result["state"] = "STALE"
            warnings.append(f"Verification check {key} is {state.lower()}.")
        elif not _filled(evidence) or _unresolved(reason):
            warnings.append(f"Verification check {key} needs completed evidence.")
    missing = CHECKS.difference(states)
    if missing:
        warnings.append("Missing verification checks " + ", ".join(sorted(missing, key=int)) + ".")
    if not warnings:
        result["state"] = "MATCHED"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Project-relative Markdown report under quality_reports/")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--noncomputational", action="store_true",
                        help="Only for a theory-only paper with justified Code and Data exclusions.")
    args = parser.parse_args()
    check = inspect_report(".", args.report, args.revision, computational=not args.noncomputational)
    print(json.dumps(check, indent=2))
    return 0 if check["state"] == "MATCHED" else 1


if __name__ == "__main__":
    sys.exit(main())
