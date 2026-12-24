"""Shared, read-only interpretation of review records for both HTML views."""

import re


def score_value(value):
    """Return a finite reported score on the 0–100 scale, preserving zero."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:/\s*100)?", str(value).strip())
    if match:
        score = float(match[1])
        if 0 <= score <= 100:
            return score
    return None


def review_state(value):
    label = " ".join(str(value or "").strip(" *\x60").replace("_", " ").replace("-", " ").upper().split())
    aliases = {"PASS": "PASSED", "FAIL": "FAILED", "N/A": "NOT APPLICABLE",
               "INCOMPLETE": "PENDING", "IN PROGRESS": "PENDING"}
    label = aliases.get(label, label)
    return label if label in {"PASSED", "FAILED", "PENDING", "BLOCKED", "STALE", "NOT APPLICABLE"} else "UNKNOWN"


def gate_field(text, label, *, conflict=""):
    values = {m[1].strip().strip("*\x60").strip() for m in re.finditer(
        r"^[ \t#*]*" + label + r"[ \t*]*:[ \t*]*([^\n]*)$", text, re.I | re.M)}
    if not values:
        return ""
    return values.pop() if len(values) == 1 else conflict


def report_lines(text):
    """Exclude examples and quotes. Legacy reports fence their actual threshold rows."""
    lines = []
    fence = ""
    after_result = False
    for raw in re.sub(r"<!--.*?(?:-->|$)", "", text, flags=re.S).splitlines():
        line = raw.strip()
        marker = re.match(r"^(\x60{3,}|~{3,})", line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence):
                fence, after_result = "", False
            elif after_result and re.match(r"^(Commit|PR|Submission)\s+gate\b", line, re.I):
                lines.append(line)
        elif marker:
            fence = marker[1]
        elif line.startswith(">"):
            after_result = False
        else:
            lines.append(line)
            if line:
                after_result = bool(re.match(r"^[#*\s]*Gate Result[*\s]*:", line, re.I))
    return lines


def field(text, label, *, conflict=""):
    """Accept bold labels, bullet fields or headings, never the next line."""
    pattern = r"^(?:[-*] +)?(?:#{1,6} +|\*\*)" + re.escape(label) + r"[ *]*:[ *]*(.*)$"
    values = {m[1].strip().strip("*").strip() for m in re.finditer(pattern, text, re.I | re.M)}
    if not values:
        return ""
    return values.pop() if len(values) == 1 else conflict


def section(text, heading):
    """Include status after the colon in e.g. '## Sanity Checks: PENDING'."""
    pattern = (r"^##[ \t]+" + re.escape(heading) +
               r"(?:[ \t]+\([^\n]*?\))?[ \t]*(?::[ \t]*([^\n]*))?$"
               r"(.*?)(?=^##[ \t]+|\Z)")
    match = re.search(pattern, text, re.M | re.S | re.I)
    return ((match[1] or "") + match[2]).strip().removesuffix("\n---").strip() if match else ""


def table_cells(line):
    row = line.strip().removeprefix("|").removesuffix("|")
    return [c.replace(r"\|", "|").strip().strip("*`").strip()
            for c in re.split(r"(?<!\\)\|", row)]


def code_rows(text):
    """Read the current three columns and the older numbered four columns."""
    rows = []
    for line in section(text, "Code Quality").splitlines():
        if not line.startswith("|"):
            continue
        cells = table_cells(line)
        if all(re.fullmatch(r"[-: ]*", c) for c in cells):
            continue
        if len(cells) == 3:
            cells.insert(0, str(len(rows) + 5))
        if len(cells) != 4:
            rows.append(dict(num="", category="Unparsed row", status="unknown", issues=line))
        elif cells[2].lower() not in {"status", "state"}:
            rows.append(dict(zip(("num", "category", "status", "issues"), cells)))
    return rows


def qualified_score(value):
    """Do not truncate decimals or invent a zero for an absent/invalid score."""
    raw = value.strip()
    provisional = bool(re.search(r"\bprovisional\b", raw, re.I))
    if provisional:
        raw = re.sub(r"(?i)\(?\bprovisional\b\)?", "", raw).strip(" :,-")
    return score_value(raw), provisional


def review_metadata(text, *, code=False):
    """Common published fields. Scores describe the review, never authorize a gate."""
    body = "\n".join(report_lines(text))
    score, provisional = qualified_score(field(body, "Overall Score") or field(body, "Score"))
    finality = field(body, "Score status", conflict="conflicting").lower()
    status = field(body, "Status", conflict="conflicting")
    provisional |= bool(finality and finality != "final") or bool(field(body, "Provisional"))
    if status and review_state(status) != "PASSED" and status.upper() not in {"COMPLETE", "COMPLETED"}:
        provisional = True
    review = {
        "score": score, "scope": field(body, "Scope"), "revision": field(body, "Artifact / revision"),
        "evidence": field(body, "Evidence") or field(body, "Coverage and evidence"),
        "pending": field(body, "Pending or N/A"), "mode": field(body, "Review mode") or field(body, "Mode"),
        "recommendation": field(body, "Recommendation"), "decision": field(body, "Decision"),
        "assessment": field(body, "Overall assessment"), "status": status,
    }
    if re.search(r"\b(pending|unresolved|stale|incomplete|missing|unavailable|not reviewed)\b",
                 review["pending"], re.I) and not re.match(r"^(none|no pending)\b", review["pending"], re.I):
        provisional = True
    if code:
        rows = review["quality_matrix"] = code_rows(body)
        for row in rows:
            state = review_state(row["status"])
            if row["status"].upper() == "OK" or state == "PASSED":
                continue
            if state != "NOT APPLICABLE" or not row["issues"]:
                provisional = True
        for key in ("Sanity Checks", "Numerical Discipline", "Code-Strategy Alignment", "Robustness",
                    "Completion and Escalation", "Escalation Status"):
            value = section(body, key)
            if re.search(r"(?:^|:\s*)\**(PENDING|STALE|FAIL(?:ED)?|INCOMPLETE|DEVIATION|CONCERNS|UNRESOLVED)\b",
                         value, re.I | re.M):
                provisional = True
    review["provisional"] = provisional
    return review


PROXIMITY = ("Direct competitor", "Closely related", "Related", "Background", "Tangential")


def literature_entries(text):
    """Read discovery entries with or without a category. Keep ambiguous ranks unranked."""
    text = "\n".join(report_lines(text))
    category = "Uncategorized"
    papers = []
    # An individual entry template has explicit citation and title fields.
    if not re.search(r"^### ", text, re.M) and field(text, "Citation"):
        text = "### " + field(text, "Citation") + " — " + field(text, "Title") + "\n" + re.sub(
            r"^## .*$", "", text, flags=re.M)
    for match in re.finditer(r"^(#{2,3}) +([^\n]+)\n?(.*?)(?=^#{2,3} |\Z)", text, re.M | re.S):
        level, title, entry = match.groups()
        if level == "##":
            category = title.strip()
            continue
        author, _, short = re.match(r"(.+?)(?:([—–]| +-) +(.+))?$", title.strip()).groups()
        year = re.search(r"\((\d{4})[a-z]?\)", author)
        rank = field(entry, "Proximity")
        journal = field(entry, "Journal")
        if not (year or rank or journal or field(entry, "Main contribution")):
            continue
        # A bare legacy number may use the reverse scale. Never infer its meaning.
        parsed = re.fullmatch(r"([1-5])\s*[—–:-]\s*(.+)", rank)
        known = parsed and PROXIMITY[int(parsed[1])-1].lower() == parsed[2].lower()
        papers.append({
            "category": category, "author_year": author.strip(), "short_title": short or "",
            "author_only": re.sub(r"\s*\(\d{4}[a-z]?\)", "", author).strip(),
            "year": int(year[1]) if year else 0, "journal": journal,
            "proximity": int(parsed[1]) if known else None, "proximity_label": rank,
            "contribution": field(entry, "Main contribution"),
            "strategy": field(entry, "Identification strategy") or field(entry, "Type"),
            "finding": field(entry, "Key finding"), "relevance": field(entry, "Relevance"),
        })
    return papers
