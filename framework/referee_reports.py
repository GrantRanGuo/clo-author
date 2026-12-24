"""Read a single referee report for display. This never evaluates a gate.

Current reports go through the coordinator's format checks. Historical
reports support an arithmetic reconstruction only, never an inferred sign-off.
"""

from decimal import Decimal
import re

from .referee_handoff import LABELS, check_report
from .referee_scoring import calculate, load_registry
from .review_records import field, report_lines, review_metadata, score_value, section, table_cells


def referee_role(text, filename=""):
    """Prefer an explicit title over incidental words in a path or paper title."""
    lines = report_lines(text)
    title = next((line for line in lines if line.startswith("# ")), "")
    match = re.match(r"^#\s+(?:referee report\s*[-:—]\s*)?(domain|methods|editorial|decision)\b", title, re.I)
    if match:
        return "editorial" if match[1].lower() in ("editorial", "decision") else match[1].lower()
    return next((role for role in ("domain", "methods", "editorial") if role in filename.lower()), "")


def _key(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower().replace("&", " and ")).strip()


def _rubric(role, paper_type):
    if role == "domain":
        return "domain"
    kind = _key(re.split("[,;]", paper_type)[0])
    kinds = {"reduced form": "reduced-form", "structural": "structural", "theory only": "theory-only",
             "theory empirics": "theory-empirics", "theory and empirics": "theory-empirics",
             "descriptive": "descriptive", "descriptive measurement": "descriptive"}
    if role != "methods" or kind not in kinds:
        raise ValueError("Unknown legacy role or paper type. Identify the rubric before use.")
    return "methods/" + kinds[kind]


def _header_lines(lines):
    # Older reports put recommendation, finality and score on a single line.
    for line in lines:
        if line.startswith("|"):
            continue
        for part in re.split(r"(?<=\s)(?=\*\*[^*:\n]+:\*\*)", line):
            part = part.strip().rstrip("| ").strip()
            part = re.sub(r"^(?:(?:[-+*•]|\d+[.)])\s+)+", "", part)
            label, sep, value = part.partition(":")
            if sep and label.lower() in (*LABELS, "round", "decision", "revision", "status", "provisional"):
                part = f"**{label}:** {value.strip()}"
            yield part


def report_fields(text):
    """Separate adjacent metadata before reading referee or editor fields."""
    return "\n".join(_header_lines(report_lines(text)))


def _claims(lines):
    claims = {"reported": [], "subtotal": []}
    for line in lines:
        match = re.fullmatch(r"(?:[-+*•] |\d+[.)] )?[#* ]*(overall score|score|(?:weighted )?subtotal)"
                             r"[* ]*:[* ]*(.*)", line, re.I)
        if match:
            key = "subtotal" if "subtotal" in match[1].lower() else "reported"
            claims[key].append(match[2].strip("* "))
        elif re.match(r"^\*\*Score arithmetic:", line, re.I):
            match = re.search(r"=\s*([\d.]+)(?:,\s*reported as .*)?$", line)
            claims["subtotal"].append(match[1] if match else line)
    return claims


def _printed(text):
    """Permit known display suffixes without extracting digits from arbitrary text."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:/\s*100)?(?:\s*(?:,\s*final\s*)?"
                         r"\((?:final(?: for [^()\d]+)?|provisional|rounded (?:up |down )?to [\d.]+|"
                         r"identification \d[^()]*)\))?\.?", text, re.I)
    if not match:
        raise ValueError("Unclear printed total. Check the original report.")
    return match[1]


def _rows(lines, claims):
    """Keep empty cells, duplicate rows and escaped pipes. Ignore other tables."""
    rows = []
    for i, line in enumerate(lines):
        if "|" not in line:
            continue
        headings = table_cells(line)
        names = [_key(h) for h in headings]
        if names[:2] in (["dimension", "weight"], ["dimension", "score"]):
            weighted = names[1] == "weight"
            index = 2 if weighted else 1
            if len(names) <= index or names[index] not in ("score", "score 100", "points"):
                raise ValueError("Unrecognized dimension table.")
            for entry in lines[i + 1:]:
                if "|" not in entry:
                    break
                cells = table_cells(entry)
                if all(re.fullmatch(r":?-+:?", c) for c in cells):
                    continue
                if len(cells) != len(headings):
                    raise ValueError("Inconsistent dimension columns.")
                weight = cells[1] if weighted else None
                if _key(cells[0]) in ("weighted", "total", "subtotal", "weighted total"):
                    if weight not in ("100%", "100", "", None):
                        raise ValueError("Unexpected subtotal weight.")
                    claims["subtotal"].append(cells[index])
                else:
                    rows.append((cells[0], weight, cells[index], " | ".join(cells[index + 1:])))
        elif len(headings) == 5 and all(re.search(r"\s\d+%$", h) for h in headings):
            values = table_cells(lines[i + 2]) if i + 2 < len(lines) else []
            separator = table_cells(lines[i + 1]) if i + 1 < len(lines) else []
            if len(values) != 5 or len(separator) != 5 or not all(re.fullmatch(r":?-+:?", x) for x in separator):
                raise ValueError("Incomplete horizontal dimension table.")
            if i + 3 < len(lines) and len(table_cells(lines[i + 3])) >= 5:
                raise ValueError("Extra row in horizontal dimension table.")
            rows.extend((*h.rsplit(None, 1), p, "") for h, p in zip(headings, values))
    for total in claims["reported"]:
        inline = re.search(r"\((identification \d[^()]*)\)\.?$", total, re.I)
        if inline:
            for item in inline[1].split(","):
                name, _, value = item.strip().rpartition(" ")
                rows.append((name, None, value, ""))
    return rows


def _legacy(rows, claims, role, kind, state):
    rubric = _rubric(role, kind)
    specs = load_registry()["rubrics"][rubric]
    ids = {_key(label): key for key, spec in specs.items() for label in (key, spec["label"])}
    if role == "domain":
        ids.update({"external validity": "external_validity", "journal fit": "journal_fit"})
    record = {"rubric": rubric, "rubric_version": 1, "status": state, "dimensions": []}
    for name, weight, points, _ in rows:
        key = ids.get(_key(name))
        if not key:
            raise ValueError(f"Unknown dimension {name!r} for {rubric}.")
        row = {"id": key, "score": points.removesuffix("/100").strip()}
        if weight is not None:
            row["weight"] = weight.removesuffix("%").strip()
        record["dimensions"].append(row)
    for key, values in claims.items():
        if values:
            record[key] = _printed(values[0])
    result = calculate(record)
    if rows and all(weight is None for _, weight, _, _ in rows):
        result["warnings"].append("Weights inferred from the named rubric.")
    return result


def _withheld(reason, state):
    return dict(score=None, calculated_score=None, state=state, band=None, comparisons={},
                dimensions=[], warnings=[reason], reconciliation_required=True)


def _compatible_score(value):
    """Omit a legacy JSON number if converting it would change its value."""
    n = score_value(value)
    if n is not None and Decimal(str(n)) == Decimal(value):
        return n
    return None


def read_referee(text, role):
    """Return display metadata plus the same exact audit for both consumers."""
    lines = report_lines(text)
    headers = list(_header_lines(lines))
    body = "\n".join(headers)
    meta = review_metadata(body)
    meta["revision"] = meta["revision"] or field(body, "Revision")
    meta["recommendation"] = (meta["recommendation"] or field(body, "Recommendation (to the editor)")
                              or field(body, "Recommendation to editor"))
    kind = field(body, "Paper type") or field(body, "Paper type / design")
    current = bool(re.search(r"(?im)^[#* +\-]*(?:rubric(?: version)?|assignment|blocking findings|"
                             r"pending checks|exclusions)[* ]*:", body))
    mode = meta["mode"]
    paper = field(body, "Paper")
    assignment = field(body, "Assignment")
    exclusions = field(body, "Exclusions")
    remediation = bool(re.match(r"(remediation|R&R)\b", mode, re.I))
    declared = field(body, "Score status")
    blockers = field(body, "Blocking findings")
    pending = field(body, "Pending checks")
    save = re.search(r"(?im)^[#* ]*(?:File save|Save status)[* ]*:[* ]*(pending|failed)\b", body)
    state = "pending" if current else "provisional"
    if declared.lower() in ("failed", "stale", "pending", "provisional"):
        state = declared.lower()
    if blockers and blockers.lower() not in ("none", "none."):
        state = "failed"

    claims = _claims(headers)
    rows = []
    archived_headline = None
    complete = False if current else None
    try:
        if "\ufffd" in text:
            raise ValueError("Replacement character in the report. Check the source encoding.")
        table = section("\n".join(lines), "Dimension Scores").splitlines() if current else lines
        rows = _rows([line for line in table if line], claims)
        if any(len(values) > 1 for values in claims.values()):
            raise ValueError("Multiple printed totals for the same field.")
        if current:
            checked = check_report(text, role, meta["revision"], kind, remediation=remediation)
            result = checked["calculation"]
            complete = checked["checks_complete"]
            paper, assignment = checked["paper"], checked["assignment"]
            meta["evidence"], exclusions = checked["coverage"], checked["exclusions"]
            meta["recommendation"] = checked["recommendation"]
            mode, declared = checked["review_mode"], checked["reported_status"]
            blockers, pending = checked["blocking_findings"], checked["pending_checks"]
            if result["score"] is not None and meta["provisional"]:
                complete = False
                status = meta["status"].lower()
                result.update(score=None, state=status if status in ("stale", "failed") else "pending",
                              reconciliation_required=True)
                result["warnings"].append("Conflicting status or unresolved checks. Reconcile before use.")
            if result["calculated_score"] is not None and any(
                    values and key not in result["comparisons"] for key, values in claims.items()):
                result.update(score=None, reconciliation_required=True)
                if result["state"] == "calculated":
                    result["state"] = "pending"
                result["warnings"].append("Additional printed total outside the score fields. Verify the original.")
        elif not rows and claims["reported"]:
            number = _printed(claims["reported"][0])
            if not claims["subtotal"] and not any(line.startswith("|") for line in lines):
                archived_headline = _compatible_score(number)
            result = _withheld("No dimension rows to verify the reported score.", state)
        else:
            result = _legacy(rows, claims, role, kind, state)
    except (ValueError, OSError) as exc:
        result = _withheld(str(exc), state)

    if not current:
        result["warnings"].insert(0, "Legacy report. Arithmetic only, finality unverified.")
    if save:
        result["warnings"].append("The original return records a pending or failed save.")
    audit = dict(result, role=role, format="v1" if current else "legacy", paper_type=kind,
                 checks_complete=complete,
                 revision=meta["revision"], recommendation=meta["recommendation"],
                 save_status=save[1].lower() if save else None,
                 reported_status=declared, pending_checks=pending, blocking_findings=blockers,
                 exclusions=exclusions, legacy_limits=meta["pending"],
                 remediation=remediation, **claims)
    # Keep the historical numeric field for headline-only archives. A usable
    # score is always taken from score_audit.score, which stays null here.
    score = archived_headline if archived_headline is not None else _compatible_score(result["score"])
    dimensions = [dict(name=name, weight=(weight or "").removesuffix("%"),
                       score=points.removesuffix("/100").strip(), notes=notes)
                  for name, weight, points, notes in rows]
    return dict(meta, mode=mode, score=score, provisional=result["score"] is None, score_audit=audit,
                dimensions=dimensions, paper=paper, date=field(body, "Date"),
                paper_type=kind, assignment=assignment)
