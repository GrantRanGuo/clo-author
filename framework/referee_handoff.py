"""Check a pair of version 1 reports for the editor without changing either.

Only the current peer-review-v1 format is accepted. The editor must read both
originals. This check cannot establish independence or substantive coverage.
"""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from .referee_scoring import calculate, load_registry, STATES
from .review_records import report_lines, table_cells


FIELDS = ("Reviewer", "Assignment", "Date", "Paper", "Artifact / revision", "Paper type",
          "Rubric", "Rubric version", "Review mode", "Coverage and evidence", "Pending checks",
          "Exclusions", "Blocking findings", "Score status", "Recommendation")
LABELS = {field.casefold(): field for field in (*FIELDS, "Score")}
LABELS["overall score"] = "Score"
LABELS["weighted subtotal"] = LABELS["subtotal"] = "Subtotal"


def _filled(value):
    return value and not re.fullmatch(r"\[.*\]|[-—]+|TBD|N/A", value, re.I)


def _placeholder(value):
    return re.fullmatch(r"(?:pending|unavailable|unknown|missing|incomplete|not (?:done|reviewed|verified|"
                        r"available|provided)|no evidence|tbd|n/a)\.?", value.strip("* "), re.I)


def _empty_list(value):
    return value.casefold() in ("none", "none.")


def _issues(lines):
    """Each numbered concern needs its own evidence and resolution condition."""
    if len(lines) == 1 and _empty_list(lines[0]):
        return
    issues = re.split(r"(?m)^\d+[.)]\s+", "\n".join(lines))
    if issues[0] or len(issues) < 2:
        raise ValueError("Expected numbered major issues or None.")
    for issue in issues[1:]:
        concern, _, remedy = issue.partition("**What would change my mind:**")
        evidence = re.sub(r"^\*\*[^*]+\*\*", "", concern).strip(" \t\n:–—-")
        if ("[Issue title]" in concern or "[Evidence, consequence and suggested remedy]" in concern
                or not _filled(evidence) or _empty_list(evidence) or not _filled(remedy.strip())
                or _empty_list(remedy.strip())):
            raise ValueError("Each major issue needs evidence and a resolution condition.")


def _parts(text, role, remediation):
    """Keep every row and reject duplicates before building the calculation."""
    lines = [line for line in report_lines(text) if line]
    if not lines or lines[0] != f"# {role.title()} Referee Report":
        raise ValueError(f"Expected the {role} referee's original report.")
    fields, sections = {}, {}
    section = None
    for line in lines[1:]:
        if line.startswith("# "):
            raise ValueError("Multiple report titles.")
        # Also catch a stray printed score or a duplicate with different emphasis.
        prefix, colon, value = re.sub(r"^(?:(?:[-+*•]|\d+[.)])\s+)+", "", line).partition(":")
        label = LABELS.get(" ".join(prefix.strip("#*_ ").casefold().split()))
        if label:
            if not colon:
                raise ValueError(f"Expected {label} and its value on one line.")
            if label in fields:
                raise ValueError(f"Duplicate {label} field.")
            fields[label] = value.removeprefix("**").strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip().casefold()
            if section in sections:
                raise ValueError(f"Duplicate {section} section.")
            sections[section] = []
        elif section is not None and line != "---":
            sections[section].append(line)

    for key in FIELDS:
        if not _filled(fields.get(key)) or (
                key not in ("Pending checks", "Exclusions", "Blocking findings") and _empty_list(fields[key])):
            raise ValueError(f"Missing {key} in the {role} report.")
    for key in ("Assignment", "Date", "Paper", "Artifact / revision", "Review mode", "Coverage and evidence"):
        if _placeholder(fields[key]):
            raise ValueError(f"Unresolved {key} in the {role} report.")
    specific = ("Missing Literature",) if role == "domain" else ("Sanity Check Results", "Technical Suggestions")
    labeled = bool(re.match(r"(remediation|R&R)\b", fields["Review mode"], re.I))
    if labeled != remediation or ("r&r mode addendum" in sections) != remediation:
        raise ValueError("Check the remediation assignment, review mode and R&R Mode Addendum.")
    if remediation:
        specific += ("R&R Mode Addendum",)
    for name in ("Summary", "Major Issues", "Minor Issues", "Questions for the Authors",
                 "What the Paper Gets Right", *specific):
        if not any(_filled(line) and (name not in ("Summary", "R&R Mode Addendum") or not _empty_list(line))
                   for line in sections.get(name.casefold(), [])):
            raise ValueError(f"Missing or empty {name} section.")
    _issues(sections["major issues"])
    return fields, sections.get("dimension scores", [])


def _number(text):
    return text.removesuffix("/100").strip()


def _dimensions(lines, record):
    cells = [table_cells(line) for line in lines]
    if (len(cells) < 3 or cells[0] != ["Dimension", "Weight", "Score", "Notes"]
            or len(cells[1]) != 4 or not all(re.fullmatch(r":?-{3,}:?", c) for c in cells[1])):
        raise ValueError("Expected the version 1 Dimension Scores table.")
    for row in cells[2:]:
        if len(row) != 4:
            raise ValueError("Expected four columns in every dimension row.")
        key, weight, points, notes = row
        if key.casefold() in ("weighted", "total", "subtotal"):
            if "subtotal" in record or weight != "100%":
                raise ValueError("Ambiguous weighted subtotal.")
            record["subtotal"] = _number(points)
            continue
        if not _filled(notes) or _placeholder(notes) or _empty_list(notes) or not weight.endswith("%"):
            raise ValueError(f"Expected weight and evidence for {key}.")
        record["dimensions"].append({"id": key, "weight": weight[:-1], "score": points})


def check_report(text, role, revision, paper_type, *, remediation=False):
    """Validate assignment identity and preserve the original recommendation."""
    fields, rows = _parts(text, role, remediation)
    rubric = "domain" if role == "domain" else "methods/" + paper_type
    expected = {"Reviewer": role + "-referee", "Artifact / revision": revision,
                "Paper type": paper_type, "Rubric": rubric, "Rubric version": "1"}
    for key, value in expected.items():
        if fields[key] != value:
            raise ValueError(f"{key} must match {value!r}.")
    registry = load_registry()
    if "methods/" + paper_type not in registry["rubrics"]:
        raise ValueError("Unknown assigned paper type.")
    recommendation = fields["Recommendation"]
    if recommendation not in registry["bands"] and recommendation != "Pending":
        raise ValueError("Unknown referee recommendation.")
    status = fields["Score status"]
    if status not in STATES:
        raise ValueError("Unknown score status.")
    pending = not _empty_list(fields["Pending checks"])
    blocked = not _empty_list(fields["Blocking findings"])
    if status == "failed" and not blocked:
        raise ValueError("Failed review without a stated blocking finding. Reconcile with the referee.")
    complete = status in ("final", "failed") and not pending and recommendation != "Pending"
    if blocked:
        status = "failed"
    elif not complete and status == "final":
        status = "pending"
    record = {"rubric_version": 1, "rubric": rubric, "status": status, "dimensions": []}
    if "Score" in fields:
        record["reported"] = _number(fields["Score"])
    if "Subtotal" in fields:
        record["subtotal"] = _number(fields["Subtotal"])
    _dimensions(rows, record)
    result = calculate(record)
    if result["calculated_score"] is None:
        complete = False
    if not complete:
        result["warnings"].append("Incomplete review. Leave editorial synthesis pending.")
    return {"paper": fields["Paper"], "assignment": fields["Assignment"],
            "checks_complete": complete, "recommendation": recommendation,
            "review_mode": fields["Review mode"], "reported_status": fields["Score status"],
            "coverage": fields["Coverage and evidence"], "exclusions": fields["Exclusions"],
            "pending_checks": fields["Pending checks"],
            "blocking_findings": fields["Blocking findings"], "calculation": result}


def absolute_local_path(path):
    path = Path(os.path.abspath(path))
    # macOS exposes system-owned /tmp and /var as aliases for /private.
    if sys.platform == "darwin" and len(path.parts) > 1 and path.parts[1] in {"tmp", "var"}:
        alias = Path("/") / path.parts[1]
        info = alias.lstat()
        if stat.S_ISLNK(info.st_mode) and info.st_uid == 0 and os.readlink(alias) == "private/" + alias.name:
            return Path("/private").joinpath(*path.parts[1:])
    return path


def read_report_bytes(path, *, root=None):
    """Pin each project directory and open only an explicit, regular Markdown file."""
    parts = path.split("/")
    if (parts[0] != "quality_reports" or not path.endswith(".md") or "\\" in path
            or any(p in ("", ".", "..") for p in parts)):
        raise ValueError("Expected a project-relative Markdown path under quality_reports.")
    with ExitStack() as stack:
        parent = None
        directories = parts[:-1]
        if root is not None:
            directories = [*absolute_local_path(root).parts, *directories]
        previous = ""
        for part in directories:
            if part.casefold() == "mirror" and previous.casefold() == "data":
                raise ValueError("The data mirror is outside the report scope.")
            previous = part
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, parent)
        before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("Expected a regular report without links.")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            if not os.path.samestat(before, os.fstat(fd)):
                raise ValueError("Report changed while opening.")
            raw = stream.read()
            after = os.fstat(fd)
            if (after.st_nlink != 1 or before.st_mtime_ns != after.st_mtime_ns
                    or before.st_size != len(raw)):
                raise ValueError("Report changed while reading.")
            return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Exact artifact and revision identifier")
    parser.add_argument("--paper-type", required=True)
    parser.add_argument("--remediation", action="store_true", help="Expect labeled reviews with R&R addenda")
    for role in ("domain", "methods"):
        parser.add_argument("--" + role, required=True, help="Markdown path or - for one verbatim return")
    args = parser.parse_args()
    if args.domain == args.methods == "-":
        parser.error("Only one report can use standard input.")
    reports = {}
    for role in ("domain", "methods"):
        path = getattr(args, role)
        item = reports[role] = {"source": "standard input" if path == "-" else path,
                                "save_pending": path == "-", "checks_complete": False}
        try:
            raw = sys.stdin.buffer.read() if path == "-" else read_report_bytes(path)
            item["sha256"] = hashlib.sha256(raw).hexdigest()
            item.update(check_report(raw.decode("utf-8"), role, args.revision, args.paper_type,
                                     remediation=args.remediation))
        except (ValueError, OSError) as error:
            item.update(error=str(error), reconciliation_required=True)

    titles = {" ".join(item["paper"].casefold().split()) for item in reports.values() if "paper" in item}
    if len(titles) > 1:
        for item in reports.values():
            item["checks_complete"] = False
            calc = item["calculation"]
            calc.update(score=None, reconciliation_required=True)
            if calc["state"] == "calculated":
                calc["state"] = "pending"
            calc["warnings"].append("Paper titles differ. Reconcile the pair before synthesis.")

    for role, item in reports.items():
        warnings = [item["error"]] if "error" in item else item["calculation"]["warnings"]
        for warning in warnings:
            print(f"{role} warning: {warning}", file=sys.stderr)
    complete = all(item["checks_complete"] for item in reports.values())
    scores = all(item.get("calculation", {}).get("score") is not None for item in reports.values())
    print(json.dumps({"revision": args.revision, "paper_type": args.paper_type,
                      "checks_complete": complete, "reports": reports}, indent=2, ensure_ascii=False))
    return 0 if complete and scores else 1


if __name__ == "__main__":
    sys.exit(main())
