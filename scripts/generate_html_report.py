#!/usr/bin/env python3
"""
Generate self-contained HTML detail reports from clo-author markdown reports.

Subcommands:
    peer-review   Combine domain + methods referee + editorial decision
    code-audit    Interactive code audit report
    strategy      Strategy review with phase accordion
    quality-gate  Quality gate dashboard
    literature    Filterable annotated bibliography

Usage:
    python3 scripts/generate_html_report.py peer-review \
        quality_reports/reviews/YYYY-MM-DD_referee_domain.md \
        quality_reports/reviews/YYYY-MM-DD_referee_methods.md \
        quality_reports/reviews/YYYY-MM-DD_editorial_decision.md \
        [--output quality_reports/reviews/YYYY-MM-DD_peer_review.html]
"""

import argparse
import json
import os
import re
import stat
import sys
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.quality_gate import REFERENCE_DIRS, gate_status, parse_quality_gate as read_scorecard
from framework.referee_reports import read_referee, referee_role, report_fields
from framework.review_records import (
    field as extract_field, literature_entries, report_lines, review_metadata,
    review_state, section as extract_section,
)
from scripts.generate_dashboard import (
    build_quality_panel, directory_handle, file_info,
    publish_dashboard, read_local_text, referee_details, score_color, score_pill_class, status_pill_class,
)


def find_base_dir():
    return Path(__file__).resolve().parent.parent / "templates" / "html" / "base"


def load_base_assets():
    base = find_base_dir()
    css = read_local_text(base / "styles.css")
    js = read_local_text(base / "components.js")
    return css, js


# ---------- Markdown Helpers ----------

def md_to_html(text):
    """Minimal markdown to HTML: bold, italic, code, links, paragraphs."""
    text = escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    text = re.sub(r'\[([^\]]+)\]\(((?:https?://|#|\.{1,2}/)[^)]+)\)', r'<a href="\2">\1</a>', text)
    paragraphs = text.strip().split("\n\n")
    return "".join(f"<p>{p.strip()}</p>" for p in paragraphs if p.strip())





def parse_major_comments(text):
    comments = []
    parts = re.split(r'^(\d+)[.)][ \t]+', text, flags=re.M)
    i = 1
    while i < len(parts) - 1:
        num = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        title_match = re.match(r'\*\*([^\n]+?)\*\*\s*(.*)', body, re.DOTALL)
        if title_match:
            title = title_match.group(1).strip()
            rest = title_match.group(2).strip()
        else:
            lines = body.strip().split("\n", 1)
            title = lines[0].strip().rstrip("*").strip()
            rest = lines[1].strip() if len(lines) > 1 else ""

        cwcm_match = re.search(r'(?:-+ )?\*\*What would change my mind:\*\*\s*(.*)', rest, re.DOTALL)

        main_text = rest
        cwcm_text = ""
        if cwcm_match:
            cwcm_text = cwcm_match.group(1).strip()
            main_text = rest[:cwcm_match.start()].strip()

        comments.append({
            "num": num,
            "title": title,
            "text": main_text,
            "cwcm": cwcm_text,
        })
        i += 2

    return comments


def parse_numbered_list(text):
    items = []
    for m in re.finditer(r'(\d+)\.\s+(.+?)(?=\n\d+\.|\Z)', text, re.DOTALL):
        items.append(m.group(2).strip())
    if not items:
        for line in text.strip().split("\n"):
            line = line.strip().lstrip("-").lstrip("*").strip()
            if line:
                items.append(line)
    return items


def parse_bullet_list(text):
    items = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if line.startswith("- ") or line.startswith("* "):
            items.append(line[2:].strip())
        elif line:
            items.append(line)
    return items


# ---------- Peer Review Parser ----------

def _parse_referee(text, role):
    data = read_referee(text, role)
    clean = "\n".join(report_lines(text))
    if data["score_audit"]["format"] == "legacy":
        data["legacy_text"] = clean
    major = extract_section(clean, "Major Comments") or extract_section(clean, "Major Issues")
    minor = extract_section(clean, "Minor Comments") or extract_section(clean, "Minor Issues")
    data.update(summary=extract_section(clean, "Summary"), major_comments=parse_major_comments(major),
                minor_comments=parse_numbered_list(minor),
                questions=parse_numbered_list(extract_section(clean, "Questions for the Authors")),
                strengths=extract_section(clean, "What the Paper Gets Right"),
                remediation=extract_section(clean, "R&R Mode Addendum"))
    return data


def parse_methods_referee(text):
    data = _parse_referee(text, "methods")
    data["design"] = extract_field(text, "Design/Approach") or extract_field(text, "Design")
    data["technical_suggestions"] = parse_bullet_list(extract_section(text, "Technical Suggestions"))
    data["sanity_checks"] = []
    notes = []
    for line in extract_section(text, "Sanity Check Results").splitlines():
        match = re.match(r'- \*\*([^:]+):\*\*\s*(\w+)\.?\s*(.*)', line)
        if match:
            data["sanity_checks"].append(dict(name=match[1], status=match[2], detail=match[3].strip()))
        else:
            notes.append(line)
    data["sanity_notes"] = "\n".join(notes)
    return data


def parse_domain_referee(text):
    data = _parse_referee(text, "domain")
    data["field"] = extract_field(text, "Field")
    data["calibrated_to"] = extract_field(text, "Calibrated to")
    data["missing_literature"] = parse_bullet_list(extract_section(text, "Missing Literature"))
    return data


def parse_editorial_decision(text):
    fields = report_fields(text)
    identifiers = [extract_field(fields, key, conflict="Conflicting values")
                   for key in ("Artifact / revision", "Revision", "Artifact", "Paper", "Round", "Decision")]
    data = {
        "conflict": "Conflicting values" in identifiers,
        "revision": (extract_field(fields, "Artifact / revision") or extract_field(fields, "Revision")
                     or extract_field(fields, "Artifact")),
        "limits": extract_section(text, "Calculation and evidence limits"),
        "sources": extract_field(fields, "Reports"),
        "round": extract_field(fields, "Round"),
        "remaining": extract_section(text, "Remaining Concerns"),
        "rationale": extract_section(text, "Decision Rationale"),
        "date": extract_field(fields, "Date"),
        "journal": extract_field(fields, "Journal"),
        "paper": extract_field(fields, "Paper"),
        "decision": review_metadata(fields)["decision"],
        "assessment": "",
        "referee_summary": "",
        "must_address": [],
        "should_address": [],
        "may_push_back": [],
        "disagreements": "",
        "timeline": "",
    }

    data["assessment"] = (extract_section(text, "Editor's Assessment")
                          or extract_section(text, "Editor's Assessment of the Revision"))
    data["referee_summary"] = extract_section(text, "Referee Summary")

    concerns = extract_section(text, "Concerns Classification")
    must_section = re.search(r'###\s*MUST Address\s*\n(.*?)(?=\n###|\Z)', concerns, re.DOTALL)
    should_section = re.search(r'###\s*SHOULD Address\s*\n(.*?)(?=\n###|\Z)', concerns, re.DOTALL)
    may_section = re.search(r'###\s*MAY Push Back\s*\n(.*?)(?=\n###|\Z)', concerns, re.DOTALL)

    if must_section:
        data["must_address"] = parse_numbered_list(must_section.group(1))
    if should_section:
        data["should_address"] = parse_numbered_list(should_section.group(1))
    if may_section:
        data["may_push_back"] = parse_numbered_list(may_section.group(1))

    data["disagreements"] = extract_section(text, "Where Referees Disagree")
    data["timeline"] = extract_section(text, "Revision Timeline")

    return data


# ---------- Peer Review HTML Builder ----------

def report_json(data):
    return json.dumps(data).replace("<", "\\u003c")


def score_label(data):
    if data["score"] is None:
        return "Not reported"
    return f'{data["score"]:g}/100' + (" (provisional)" if data.get("provisional") else "")


def review_context(data):
    fields = (("status", "Status"), ("assignment", "Assignment"),
              ("scope", "Scope"), ("revision", "Revision"), ("mode", "Review mode"),
              ("evidence", "Evidence"), ("pending", "Pending or excluded"),
              ("numerical", "Numerical discipline"), ("escalation", "Completion and escalation"))
    return "".join(f"<p><strong>{label}</strong> {escape(data[key])}</p>"
                   for key, label in fields if data.get(key))


def decision_pill_class(decision):
    return {"accept": "pill-accept", "minor": "pill-minor", "minor revisions": "pill-minor",
            "major": "pill-major", "major revisions": "pill-major", "reject": "pill-reject"
            }.get(decision.strip().lower(), "pill-neutral")


def sanity_pill_class(status):
    s = status.lower()
    if s in ("pass", "ok"): return "pill-pass"
    if s in ("fail", "fragile"): return "pill-fail"
    return "pill-warn"


def build_dimension_bars(dimensions):
    html = ""
    for d in dimensions:
        points = d["score"]
        valid = re.fullmatch(r"\d+(?:\.\d+)?", points) and Decimal(points) <= 100
        pct = points if valid else "0"
        color = score_color(Decimal(points) if valid else None)
        weight = escape(d["weight"]) + "%" if d["weight"] else "Weight unavailable"
        html += f"""
      <div style="margin-bottom:14px">
        <div class="flex-between" style="margin-bottom:4px">
          <div>
            <span style="font-size:13.5px;color:var(--slate);font-weight:500">{escape(d['name'])}</span>
            <span style="font-family:var(--mono);font-size:11px;color:var(--g500)">{weight}</span>
          </div>
          <span style="font-family:var(--mono);font-size:13px;font-weight:600;color:var(--slate)">{escape(points or "Missing")}</span>
        </div>
        <div class="score-bar-track">
          <div class="score-bar-fill" style="width:{pct}%;background:{color}"></div>
        </div>
        <div style="font-size:12px;color:var(--g500);margin-top:3px">{escape(d.get('notes', ''))}</div>
      </div>"""
    return html


def build_major_comments_html(comments):
    html = ""
    for c in comments:
        html += f"""
      <div class="card card-bordered-left" style="margin-bottom:12px">
        <div class="collapsible-header open">
          <span style="font-family:var(--mono);font-size:11px;color:var(--clay);margin-right:4px">{c['num']}.</span>
          {escape(c['title'])}
        </div>
        <div class="collapsible-body open">
          <div style="font-size:13.5px;color:var(--g700);line-height:1.6">{md_to_html(c['text'])}</div>
          {f'''<div style="margin-top:12px;padding:12px 16px;background:var(--g100);border-radius:8px;border-left:3px solid var(--olive)">
            <div style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.08em;color:var(--olive);margin-bottom:6px">What would change my mind</div>
            <div style="font-size:13px;color:var(--g700);line-height:1.55">{md_to_html(c["cwcm"])}</div>
          </div>''' if c.get('cwcm') else ''}
        </div>
      </div>"""
    return html


def build_simple_list(items, ordered=True):
    if not items:
        return '<p style="color:var(--g500);font-size:13px;font-style:italic">None listed.</p>'
    tag = "ol" if ordered else "ul"
    li = "".join(f"<li style='margin-bottom:8px;font-size:13.5px;color:var(--g700);line-height:1.55'>{md_to_html(item)}</li>" for item in items)
    return f"<{tag} style='padding-left:20px;margin:8px 0'>{li}</{tag}>"


def build_sanity_checks_html(checks):
    if not checks:
        return ""
    html = '<div class="grid-2" style="margin:12px 0 20px">'
    for ch in checks:
        pcls = sanity_pill_class(ch["status"])
        html += f"""
      <div class="card" style="margin-bottom:0;padding:14px 16px">
        <div class="flex-between" style="margin-bottom:6px">
          <span style="font-weight:600;font-size:14px;color:var(--slate)">{escape(ch['name'])}</span>
          <span class="pill {pcls}">{escape(ch['status'])}</span>
        </div>
        <div style="font-size:12.5px;color:var(--g700);line-height:1.5">{escape(ch['detail'])}</div>
      </div>"""
    html += "</div>"
    return html


def build_editorial_tab(ed):
    dcls = decision_pill_class(ed["decision"])

    assessment_html = md_to_html(ed["assessment"]) if ed["assessment"] else ""
    ref_summary_html = md_to_html(ed["referee_summary"]) if ed["referee_summary"] else ""
    sources = "".join(f"<p><strong>{label}</strong> {escape(ed[key])}</p>"
                      for key, label in (("revision", "Revision"), ("round", "Round"), ("sources", "Reports"))
                      if ed.get(key))
    revision_html = "".join(f"<h3>{label}</h3>{md_to_html(ed[key])}"
                            for key, label in (("remaining", "Remaining Concerns"), ("rationale", "Decision Rationale"))
                            if ed.get(key))

    must_html = ""
    if ed["must_address"]:
        must_items = "".join(
            f"<li style='margin-bottom:10px;font-size:13.5px;line-height:1.55;color:var(--g700)'>{md_to_html(item)}</li>"
            for item in ed["must_address"]
        )
        must_html = f"""
      <div class="card card-red" style="margin-bottom:14px">
        <div class="collapsible-header open" style="color:var(--reject)">MUST Address ({len(ed['must_address'])})</div>
        <div class="collapsible-body open">
          <ol style="padding-left:20px;margin:4px 0">{must_items}</ol>
        </div>
      </div>"""

    should_html = ""
    if ed["should_address"]:
        should_items = "".join(
            f"<li style='margin-bottom:10px;font-size:13.5px;line-height:1.55;color:var(--g700)'>{md_to_html(item)}</li>"
            for item in ed["should_address"]
        )
        should_html = f"""
      <div class="card card-amber" style="margin-bottom:14px">
        <div class="collapsible-header">SHOULD Address ({len(ed['should_address'])})</div>
        <div class="collapsible-body">
          <ol style="padding-left:20px;margin:4px 0">{should_items}</ol>
        </div>
      </div>"""

    may_html = ""
    if ed["may_push_back"]:
        may_items = "".join(
            f"<li style='margin-bottom:10px;font-size:13.5px;line-height:1.55;color:var(--g700)'>{md_to_html(item)}</li>"
            for item in ed["may_push_back"]
        )
        may_html = f"""
      <div class="card" style="margin-bottom:14px;border-left:3px solid var(--g300)">
        <div class="collapsible-header">MAY Push Back ({len(ed['may_push_back'])})</div>
        <div class="collapsible-body">
          <ol style="padding-left:20px;margin:4px 0">{may_items}</ol>
        </div>
      </div>"""

    disagree_html = ""
    if ed["disagreements"]:
        disagree_html = f"""
      <h3 style="margin-top:28px">Where Referees Disagree</h3>
      <div style="font-size:14px;color:var(--g700);line-height:1.6">{md_to_html(ed['disagreements'])}</div>"""

    timeline_html = ""
    if ed["timeline"]:
        timeline_html = f"""
      <h3 style="margin-top:28px">Revision Timeline</h3>
      <div style="font-size:14px;color:var(--g700);line-height:1.6">{md_to_html(ed['timeline'])}</div>"""

    return f"""
    <div id="editorial" class="tab-content active">
      <div style="padding:20px 24px;border-radius:var(--radius);margin-bottom:24px;text-align:center;
        {'background:#fce4e4;border:1.5px solid #f5b0b0' if 'reject' in ed['decision'].lower() else
         'background:#fdecd7;border:1.5px solid var(--oat)' if 'major' in ed['decision'].lower() else
         'background:#fef8e1;border:1.5px solid #f5e6a3' if 'minor' in ed['decision'].lower() else
         'background:#e8f5e9;border:1.5px solid #c3e6cb' if dcls == 'pill-accept' else
         'background:var(--g100);border:1.5px solid var(--g300)'}">
        <div style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.1em;color:var(--g500);margin-bottom:4px">Decision</div>
        <div style="font-family:var(--serif);font-size:24px;font-weight:500;color:var(--slate)">{escape(ed['decision'] or ed.get('qualification') or 'No editorial decision recorded')}</div>
        <div style="font-size:13px;color:var(--g500);margin-top:4px">{escape(ed['journal'])}</div>
      </div>

      {sources}
      <h3>Editor's Assessment</h3>
      <div style="font-size:14.5px;color:var(--g700);line-height:1.65;margin-bottom:28px">{assessment_html}</div>

      {"<h3>Referee Summary</h3><div style='font-size:14px;color:var(--g700);line-height:1.6;margin-bottom:28px'>" + ref_summary_html + "</div>" if ref_summary_html else ""}
      {"<h3>Calculation and evidence limits</h3>" + md_to_html(ed["limits"]) if ed.get("limits") else ""}

      {revision_html}
      {"<h3>Concerns Classification</h3>" if must_html or should_html or may_html else ""}
      {must_html}
      {should_html}
      {may_html}

      {disagree_html}
      {timeline_html}
    </div>"""


def build_referee_tab(data, tab_id, is_methods=False, active=False):
    final = data["score_audit"]["score"]
    color = score_color(Decimal(final) if final else None)
    rec = data["recommendation"]
    rcls = "pill-neutral" if data["provisional"] else decision_pill_class(rec)

    badges = f'<span class="pill {rcls}">{escape(rec)}</span>'
    if is_methods:
        if data.get("paper_type"):
            badges += f' <span class="pill pill-neutral">{escape(data["paper_type"])}</span>'
        if data.get("design"):
            badges += f' <span class="pill pill-neutral">{escape(data["design"])}</span>'

    dims_html = build_dimension_bars(data.get("dimensions", []))

    sanity_html = ""
    if is_methods and (data.get("sanity_checks") or data.get("sanity_notes")):
        sanity_html = f"<h3>Sanity Checks</h3>{build_sanity_checks_html(data['sanity_checks'])}"
        sanity_html += md_to_html(data["sanity_notes"])

    major_html = ""
    if data.get("major_comments"):
        major_html = f"<h3>Major Comments ({len(data['major_comments'])})</h3>{build_major_comments_html(data['major_comments'])}"

    minor_html = ""
    if data.get("minor_comments"):
        minor_html = f"<h3>Minor Comments ({len(data['minor_comments'])})</h3>{build_simple_list(data['minor_comments'])}"

    extra_sections = ""
    if is_methods and data.get("technical_suggestions"):
        extra_sections += f"<h3>Technical Suggestions</h3>{build_simple_list(data['technical_suggestions'], ordered=False)}"
    if not is_methods and data.get("missing_literature"):
        extra_sections += f"<h3>Missing Literature</h3>{build_simple_list(data['missing_literature'], ordered=False)}"
    if data.get("questions"):
        extra_sections += f"<h3>Questions for the Authors</h3>{build_simple_list(data['questions'])}"
    for key, label in (("strengths", "What the Paper Gets Right"), ("remediation", "R&amp;R Mode Addendum")):
        if data.get(key):
            extra_sections += f"<h3>{label}</h3>{md_to_html(data[key])}"
    if data.get("legacy_text"):
        extra_sections += ('<details><summary>Legacy report text · excludes quotes and code blocks</summary>'
                           '<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'
                           + escape(data["legacy_text"]) + '</pre></details>')

    return f"""
    <div id="{tab_id}" class="tab-content{' active' if active else ''}">
      <div class="flex-between" style="margin-bottom:20px">
        <div>{badges}</div>
        <div style="text-align:right">
          <span style="font-family:var(--mono);font-size:22px;font-weight:700;color:{color}">{escape(final + '/100' if final else 'Score withheld')}</span>
        </div>
      </div>

      <div style="font-size:14.5px;color:var(--g700);line-height:1.65;margin-bottom:28px">{md_to_html(data.get('summary', ''))}</div>

      {review_context(data)}
      <h3>Dimension Scores</h3>
      <div style="margin-bottom:8px">{dims_html}</div>

      {sanity_html}
      {major_html}
      {minor_html}
      {extra_sections}
    </div>"""


def _pair_warning(reviews, editorial):
    """Only compare explicitly combined records. History has no implicit pairs."""
    if editorial.get("conflict"):
        return "Conflicting editorial metadata."
    records = [*reviews, editorial]
    if len({r["revision"] for r in records if r.get("revision")}) > 1:
        return "Revision labels differ. The reports may refer to different versions."
    if len({" ".join(r["paper"].casefold().split()) for r in records if r.get("paper")}) > 1:
        return "Paper titles differ."
    current = [r["score_audit"] for r in reviews if r["score_audit"]["format"] == "v1"]
    if len({(a["paper_type"], a["remediation"]) for a in current}) > 1:
        return "Different paper types or review rounds supplied."
    if current and editorial.get("decision"):
        label = editorial.get("round", "")
        revised = re.search(r"R&R|remediation|second round|round [2-9]\b", label, re.I)
        initial = re.search(r"first[- ]round|round 1\b|new submission", label, re.I)
        if (revised and not current[0]["remediation"]) or (initial and current[0]["remediation"]):
            return "Editorial and referee rounds differ."
        if any(not a["checks_complete"] for a in current):
            return "Incomplete or stale referee review."
    return ""


def _unpaired(review, warning):
    if review is None:
        return None
    audit = review["score_audit"]
    state = "pending" if audit["state"] == "calculated" else audit["state"]
    return dict(review, score=None, provisional=True, score_audit=dict(
        audit, state=state, score=None, reconciliation_required=True,
        warnings=[*audit["warnings"], warning + " Check the original assignments."]))


def build_peer_review_html(domain, methods, editorial):
    css, js = load_base_assets()

    recorded = editorial.get("decision", "")
    warning = _pair_warning([r for r in (domain, methods) if r], editorial)
    if warning:
        domain, methods = _unpaired(domain, warning), _unpaired(methods, warning)
        editorial = dict(editorial, decision="", qualification="Editorial record unmatched")
    reviews = [item for item in (domain, methods) if item]
    paper_title = editorial.get("paper") or next((r["paper"] for r in reviews if r["paper"]), "")
    date = editorial.get("date") or next((r["date"] for r in reviews if r["date"]), "")
    journal = editorial.get("journal", "")
    decision = editorial.get("decision", "")

    has_domain = domain is not None
    has_methods = methods is not None

    # Retain the old JSON mean solely for archives containing only headlines.
    archive = all(r["score_audit"]["format"] == "legacy" and not r["dimensions"] for r in reviews)
    scores = [r["score"] for r in reviews if archive and r["score"] is not None]
    avg_score = sum(scores) / len(scores) if scores else None
    provisional = any(r["provisional"] for r in reviews)

    show_editor = bool(recorded or editorial.get("assessment") or editorial.get("referee_summary")
                       or editorial.get("limits") or not reviews)
    tabs = []
    if show_editor:
        tabs.append(("editorial", "Editorial Decision"))
    if has_domain:
        tabs.append(("domain", "Domain Referee"))
    if has_methods:
        tabs.append(("methods", "Methods Referee"))

    buttons = "".join(f'<button class="tab{" active" if i == 0 else ""}" data-target="{key}">{label}</button>'
                      for i, (key, label) in enumerate(tabs))
    tab_bar = f'<nav class="tab-bar">{buttons}</nav>'

    editorial_tab = build_editorial_tab(editorial) if show_editor else ""
    domain_tab = build_referee_tab(domain, "domain", active=not show_editor) if has_domain else ""
    methods_tab = build_referee_tab(methods, "methods", True, not show_editor and not has_domain) if has_methods else ""

    dcls = decision_pill_class(decision)

    audits = {r["score_audit"]["role"]: r["score_audit"] for r in reviews}
    score_summary = "".join(referee_details(audit) for audit in audits.values())
    if warning and recorded:
        score_summary += (f'<p class="alert alert-warning">Unmatched editorial record '
                          f'{escape(editorial["revision"])} — {escape(recorded)}</p>')

    json_data = report_json({
        "type": "peer-review",
        "generated": datetime.now().isoformat()[:19],
        "paper": paper_title,
        "journal": journal,
        "decision": decision,
        "recorded_decision": recorded,
        "pair_warning": warning,
        "referee_scores": audits,
        "domain_score": domain["score"] if has_domain else None,
        "methods_score": methods["score"] if has_methods else None,
        "avg_score": avg_score, "provisional": provisional,
        "domain_recommendation": domain["recommendation"] if has_domain else None,
        "methods_recommendation": methods["recommendation"] if has_methods else None,
    })

    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Peer Review — {escape(paper_title[:60])}</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{json_data}</script>
  <div class="page">
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Peer Review Report</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1 style="max-width:700px">{escape(paper_title)}</h1>
          <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
            <span class="pill {dcls}">{escape(decision or editorial.get("qualification") or "No editorial decision recorded")}</span>
            {"<span class='pill pill-neutral'>" + escape(journal) + "</span>" if journal else ""}
            {"<span class='pill pill-neutral'>" + escape(date) + "</span>" if date else ""}
          </div>
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
      {score_summary}
    </header>

    {tab_bar}
    {editorial_tab}
    {domain_tab}
    {methods_tab}

    <footer class="generated-footer">
      Generated {generated} by clo-author &middot;
      <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
</body>
</html>"""


# ---------- Code Audit Parser + Builder ----------

def parse_code_audit(text):
    data = {
        **review_metadata(text, code=True),
        "title": "",
        "date": extract_field(text, "Date"),
        "reviewer": extract_field(text, "Reviewer"),
        "paper_type": extract_field(text, "Paper type"),
        "alignment": {"status": "", "detail": ""},
        "code_map": [],
        "sanity_checks": [],
        "numerical": "",
        "robustness": {"done": 0, "total": 0, "checks": []},
        "score_breakdown": [],
        "escalation": "",
        "recommendations": [],
    }

    first_line = text.strip().split("\n")[0]
    m = re.match(r'#\s*Code Audit\s*[—–-]+\s*(.*)', first_line)
    if m:
        data["title"] = m.group(1).strip()

    align_section = extract_section(text, "Code-Strategy Alignment")
    if align_section:
        first_word = align_section.split()[0] if align_section.split() else ""
        data["alignment"]["status"] = first_word.rstrip(":")
        rest = align_section[len(first_word):].strip().lstrip(":")
        data["alignment"]["detail"] = rest.strip()

    map_section = extract_section(text, "Paper-to-Code Map")
    for line in map_section.split("\n"):
        line = line.strip()
        if "→" in line and not line.startswith("Paper symbol"):
            parts = [p.strip() for p in line.split("→")]
            if len(parts) >= 3:
                data["code_map"].append({"symbol": parts[0], "variable": parts[1], "script": parts[2]})

    sanity_section = extract_section(text, "Sanity Checks")
    for line in sanity_section.split("\n"):
        m = re.match(r'-\s*(\w[\w\s]*?):\s*(PASS|FLAG|FAIL)\s*[—–-]?\s*(.*)', line)
        if m:
            data["sanity_checks"].append({"name": m.group(1).strip(), "status": m.group(2), "detail": m.group(3).strip()})

    data["numerical"] = extract_section(text, "Numerical Discipline")

    robust_section = extract_section(text, "Robustness")
    done = len(re.findall(r'\[x\]', robust_section))
    total = len(re.findall(r'\[[ x]\]', robust_section))
    data["robustness"]["done"] = done
    data["robustness"]["total"] = total
    for line in robust_section.split("\n"):
        m = re.match(r'-\s*\[([ x])\]\s*(.*)', line)
        if m:
            data["robustness"]["checks"].append({"done": m.group(1) == "x", "label": m.group(2).strip()})

    breakdown_section = extract_section(text, "Score Breakdown")
    for line in breakdown_section.split("\n"):
        line = line.strip()
        if line and not line.startswith("```") and not line.startswith("Starting") and not line.startswith("Final") and not line.startswith("---"):
            m = re.match(r'(.+?):\s*([+-]?\d+)', line)
            if m:
                data["score_breakdown"].append({"item": m.group(1).strip(), "delta": int(m.group(2)), "note": ""})
                bracket = re.search(r'\[(.+?)\]', line)
                if bracket:
                    data["score_breakdown"][-1]["note"] = bracket.group(1)

    data["escalation"] = extract_section(text, "Completion and Escalation") or extract_section(text, "Escalation Status")
    data["sanity_evidence"] = sanity_section
    data["robustness"]["description"] = robust_section

    rec_section = extract_section(text, "Recommendations")
    for m in re.finditer(r'(\d+)\.\s+\*\*\[(\w+)\]\*\*\s+(.*?)(?=\n\d+\.|\Z)', rec_section, re.DOTALL):
        data["recommendations"].append({"num": m.group(1), "severity": m.group(2), "text": m.group(3).strip()})

    return data


def build_code_audit_html(data):
    css, js = load_base_assets()
    score = data["score"]
    final_score = None if data["provisional"] else score
    scls = score_pill_class(final_score)
    color = score_color(final_score)

    align_status = data["alignment"]["status"].upper()
    align_cls = {"MATCH": "pill-pass", "DEVIATION": "pill-fail"}.get(align_status, "pill-neutral")

    code_map_html = ""
    if data["code_map"]:
        rows = ""
        for m in data["code_map"]:
            rows += f"<tr><td class='mono' style='font-size:12px;color:var(--clay)'>{escape(m['symbol'])}</td><td class='mono' style='font-size:12px'>{escape(m['variable'])}</td><td class='mono' style='font-size:12px;color:var(--g500)'>{escape(m['script'])}</td></tr>"
        code_map_html = f"""
      <h3>Paper-to-Code Map</h3>
      <table class="report-table"><thead><tr><th>Paper Symbol</th><th>Variable</th><th>Script</th></tr></thead><tbody>{rows}</tbody></table>"""

    sanity_html = ""
    # Preserve the complete warning record, including free-form evidence and pending checks.
    if data["sanity_evidence"]:
        sanity_html = f'<h3>Sanity Checks</h3><div style="white-space:pre-wrap">{escape(data["sanity_evidence"])}</div>'
    robust_html = ""
    if data["robustness"]["description"]:
        robust_html = f'<h3>Robustness</h3>{escape(data["robustness"]["description"])}'
    if data["robustness"]["total"] > 0:
        pct = data["robustness"]["done"] / data["robustness"]["total"] * 100
        checks_li = ""
        for ch in data["robustness"]["checks"]:
            icon = "&#x2714;" if ch["done"] else "&#x2718;"
            color2 = "var(--accept)" if ch["done"] else "var(--reject)"
            checks_li += f'<li style="margin-bottom:6px;font-size:13px;color:var(--g700)"><span style="color:{color2};margin-right:6px">{icon}</span>{escape(ch["label"])}</li>'
        robust_html = f"""
      <h3>Robustness &nbsp;<span style="font-family:var(--mono);font-size:12px;color:var(--g500)">{data['robustness']['done']}/{data['robustness']['total']}</span></h3>
      <div class="progress-track"><div class="progress-fill" style="width:{pct:.0f}%;background:{"var(--accept)" if pct >= 80 else "var(--warn)" if pct >= 50 else "var(--reject)"}"></div></div>
      <ul style="list-style:none;padding:0;margin:12px 0">{checks_li}</ul>"""

    quality_html = ""
    if data["quality_matrix"]:
        rows = ""
        for q in data["quality_matrix"]:
            st = q["status"].upper()
            stcls = sanity_pill_class(st) if st in {"OK", "WARN"} else status_pill_class(review_state(st))
            rows += f"<tr><td class='mono' style='font-size:12px;color:var(--g500)'>{escape(q['num'])}</td><td style='font-weight:500;color:var(--slate);font-size:13px'>{escape(q['category'])}</td><td><span class='pill {stcls}'>{escape(st)}</span></td><td style='font-size:12px;color:var(--g700)'>{escape(q['issues'])}</td></tr>"
        quality_html = f"""
      <h3>Code Quality</h3>
      <table class="report-table"><thead><tr><th>#</th><th>Category</th><th>Status</th><th>Issues</th></tr></thead><tbody>{rows}</tbody></table>"""

    breakdown_html = ""
    if data["score_breakdown"]:
        items = '<div style="font-family:var(--mono);font-size:13px;margin:12px 0">'
        items += f'<div class="flex-between" style="padding:6px 0;border-bottom:1.5px solid var(--g300)"><span style="color:var(--slate);font-weight:600">Starting</span><span style="font-weight:600">100</span></div>'
        for bd in data["score_breakdown"]:
            delta_color = "var(--accept)" if bd["delta"] > 0 else "var(--reject)"
            sign = "+" if bd["delta"] > 0 else ""
            items += f'<div class="flex-between" style="padding:6px 0;border-bottom:1px solid var(--g100)"><span style="color:var(--g700)">{escape(bd["item"])}</span><span style="color:{delta_color}">{sign}{bd["delta"]}</span></div>'
        items += f'<div class="flex-between" style="padding:8px 0;font-weight:700;font-size:15px"><span style="color:var(--slate)">Reported score</span><span style="color:{color}">{score_label(data)}</span></div></div>'
        breakdown_html = f"<h3>Score Breakdown</h3>{items}"

    recs_html = ""
    if data["recommendations"]:
        items = ""
        for r in data["recommendations"]:
            sev = r["severity"].upper()
            scls3 = "pill-reject" if sev == "CRITICAL" else ("pill-major" if sev == "MAJOR" else "pill-warn")
            items += f"""<div class="card card-bordered-left" style="{'border-left-color:var(--reject)' if sev == 'CRITICAL' else 'border-left-color:var(--major-rev)' if sev == 'MAJOR' else ''}">
        <div style="margin-bottom:6px"><span class="pill {scls3}">{sev}</span></div>
        <div style="font-size:13.5px;color:var(--g700);line-height:1.55">{md_to_html(r['text'])}</div></div>"""
        recs_html = f"<h3>Recommendations</h3>{items}"

    json_data = report_json({"type": "code-audit", "generated": datetime.now().isoformat()[:19],
                             "score": score, "provisional": data["provisional"], "status": data["status"],
                             "paper_type": data["paper_type"]})
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Code Audit — {escape(data['title'][:60])}</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{json_data}</script>
  <div class="page">
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Code Audit</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1 style="max-width:700px">{escape(data['title'] or 'Code Audit')}</h1>
          <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
            <span class="pill {scls}">{score_label(data)}</span>
            <span class="pill pill-neutral">{escape(data['paper_type'])}</span>
            <span class="pill pill-neutral">{escape(data['date'])}</span>
          </div>
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
    </header>

    <section>
      {review_context(data)}
      <h3>Code-Strategy Alignment</h3>
      <div class="card {'card-red' if align_status == 'DEVIATION' else 'card-green' if align_status == 'MATCH' else ''}">
        <div style="margin-bottom:6px"><span class="pill {align_cls}">{escape(align_status or 'Not reported')}</span></div>
        <div style="font-size:14px;color:var(--g700);line-height:1.6">{md_to_html(data['alignment']['detail'])}</div>
      </div>
    </section>

    <section style="margin-top:32px">
      {code_map_html}
      {sanity_html}
      {robust_html}
      {quality_html}
      {breakdown_html}
      {recs_html}
    </section>

    <footer class="generated-footer">
      Generated {generated} by clo-author &middot;
      <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
</body>
</html>"""


# ---------- Strategy Review Parser + Builder ----------

def parse_strategy_review(text):
    data = {
        "title": "",
        "date": extract_field(text, "Date"),
        "reviewer": extract_field(text, "Reviewer"),
        "claim": {},
        "phases": [],
        "sanity_checks": [],
        "summary": {},
        "recommendations": [],
        "positives": [],
    }

    first_line = text.strip().split("\n")[0]
    m = re.match(r'#\s*Strategy Review[:\s]*(.+)', first_line)
    if m:
        data["title"] = m.group(1).strip()

    claim_section = extract_section(text, "Phase 1: Claim Identification")
    for line in claim_section.split("\n"):
        m = re.match(r'-\s*\*\*(.+?):\*\*\s*(.*)', line)
        if m:
            data["claim"][m.group(1).strip().lower().replace(" ", "_")] = m.group(2).strip()

    for phase_num in [2, 3, 4]:
        phase_pattern = rf'## Phase {phase_num}: (.+?)\n(.*?)(?=\n## Phase|\n## Summary|\Z)'
        pm = re.search(phase_pattern, text, re.DOTALL)
        if pm:
            phase = {"num": phase_num, "name": pm.group(1).strip(), "issues": []}
            issue_pattern = r'##### Issue (\d+\.\d+): (.+?)\n(.*?)(?=\n##### Issue|\n## Phase|\n###? Sanity|\n## Summary|\Z)'
            for im in re.finditer(issue_pattern, pm.group(2), re.DOTALL):
                issue = {"id": im.group(1), "title": im.group(2).strip(), "location": "", "severity": "", "problem": "", "fix": ""}
                body = im.group(3)
                loc = re.search(r'\*\*Location:\*\*\s*(.*)', body)
                if loc: issue["location"] = loc.group(1).strip()
                sev = re.search(r'\*\*Severity:\*\*\s*(.*)', body)
                if sev: issue["severity"] = sev.group(1).strip()
                prob = re.search(r'\*\*Problem:\*\*\s*(.*?)(?=\n- \*\*|\Z)', body, re.DOTALL)
                if prob: issue["problem"] = prob.group(1).strip()
                fix = re.search(r'\*\*Suggested fix:\*\*\s*(.*?)(?=\n##### |\n## |\Z)', body, re.DOTALL)
                if fix: issue["fix"] = fix.group(1).strip()
                phase["issues"].append(issue)

            sanity_in_phase = re.search(r'### Sanity Check\n(.*?)(?=\n## |\Z)', pm.group(2), re.DOTALL)
            if sanity_in_phase:
                for line in sanity_in_phase.group(1).split("\n"):
                    sm = re.match(r'-\s*\*\*(\w+):\*\*\s*(\w+)\.?\s*(.*)', line)
                    if sm:
                        data["sanity_checks"].append({"name": sm.group(1), "status": sm.group(2), "detail": sm.group(3).strip()})

            data["phases"].append(phase)

    summary_section = extract_section(text, "Summary")
    for line in summary_section.split("\n"):
        m = re.match(r'-\s*\*\*(.+?):\*\*\s*(.*)', line)
        if m:
            data["summary"][m.group(1).strip().lower()] = m.group(2).strip()

    meta = review_metadata(text)
    data["summary"]["overall assessment"] = meta["assessment"]
    data.update(meta)
    rec_section = extract_section(text, "Priority Recommendations")
    for rm in re.finditer(r'(\d+)\.\s+\*\*\[(\w+)\]\*\*\s+(.*?)(?=\n\d+\.|\Z)', rec_section, re.DOTALL):
        data["recommendations"].append({"num": rm.group(1), "severity": rm.group(2), "text": rm.group(3).strip()})

    pos_section = extract_section(text, "Positive Findings")
    data["positives"] = parse_bullet_list(pos_section)

    return data


def build_strategy_review_html(data):
    css, js = load_base_assets()

    overall = data["summary"].get("overall assessment", "")
    overall_cls = {"CRITICAL ERRORS": "pill-reject", "MAJOR ISSUES": "pill-reject",
                   "MINOR ISSUES": "pill-warn", "SOUND": "pill-pass"}.get(overall.upper(), "pill-neutral")

    if data["provisional"] and overall_cls == "pill-pass":
        overall_cls = "pill-warn"
    claim_html = ""
    if data["claim"]:
        items = "".join(f'<div style="margin-bottom:6px"><span style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:var(--g500)">{escape(k.replace("_"," "))}</span><br><span style="font-size:13.5px;color:var(--slate)">{escape(v)}</span></div>' for k, v in data["claim"].items())
        claim_html = f'<div class="card" style="display:grid;grid-template-columns:1fr 1fr;gap:12px">{items}</div>'

    phases_html = ""
    for phase in data["phases"]:
        issues_html = ""
        for iss in phase["issues"]:
            sev = iss["severity"].upper()
            sev_cls = "pill-reject" if sev == "CRITICAL" else ("pill-major" if sev == "MAJOR" else "pill-warn")
            loc_html = f'<div class="mono" style="font-size:11px;color:var(--g500);margin-bottom:8px">{escape(iss["location"])}</div>' if iss["location"] else ""
            issues_html += f"""
        <div class="card card-bordered-left" style="{'border-left-color:var(--reject)' if sev == 'CRITICAL' else 'border-left-color:var(--major-rev)' if sev == 'MAJOR' else ''}margin-bottom:12px">
          <div class="flex-between" style="margin-bottom:6px">
            <span style="font-family:var(--serif);font-weight:500;color:var(--slate);font-size:14px">{escape(iss['id'])}. {escape(iss['title'])}</span>
            <span class="pill {sev_cls}">{sev}</span>
          </div>
          {loc_html}
          <div class="collapsible-header open">Problem</div>
          <div class="collapsible-body open" style="font-size:13.5px;color:var(--g700);line-height:1.55">{md_to_html(iss['problem'])}</div>
          {f'''<div class="collapsible-header">Suggested Fix</div>
          <div class="collapsible-body" style="font-size:13.5px;color:var(--g700);line-height:1.55;padding:8px 0 8px 22px;background:var(--g100);border-radius:8px;padding:12px 16px;margin-top:4px">{md_to_html(iss["fix"])}</div>''' if iss["fix"] else ""}
        </div>"""

        issue_count = len(phase["issues"])
        phases_html += f"""
      <div style="margin-bottom:28px">
        <div class="collapsible-header open" style="font-family:var(--serif);font-size:18px;color:var(--slate)">
          Phase {phase['num']}: {escape(phase['name'])} &nbsp;<span style="font-family:var(--mono);font-size:12px;color:var(--g500)">{issue_count} issue{'s' if issue_count != 1 else ''}</span>
        </div>
        <div class="collapsible-body open">{issues_html}</div>
      </div>"""

    sanity_html = ""
    if data["sanity_checks"]:
        items = ""
        for ch in data["sanity_checks"]:
            pcls = sanity_pill_class(ch["status"])
            items += f'<div class="card" style="margin-bottom:0;padding:12px 16px"><div class="flex-between" style="margin-bottom:4px"><span style="font-weight:600;font-size:13px;color:var(--slate)">{escape(ch["name"])}</span><span class="pill {pcls}">{escape(ch["status"])}</span></div><div style="font-size:12px;color:var(--g700);line-height:1.5">{escape(ch["detail"][:200])}</div></div>'
        sanity_html = f'<h3>Sanity Checks</h3><div class="grid-2" style="margin-bottom:20px">{items}</div>'

    recs_html = ""
    if data["recommendations"]:
        items = ""
        for r in data["recommendations"]:
            sev = r["severity"].upper()
            scls = "pill-reject" if sev == "CRITICAL" else ("pill-major" if sev == "MAJOR" else "pill-warn")
            items += f'<div class="card card-bordered-left" style="{"border-left-color:var(--reject)" if sev == "CRITICAL" else "border-left-color:var(--major-rev)" if sev == "MAJOR" else ""}"><div style="margin-bottom:6px"><span class="pill {scls}">{sev}</span></div><div style="font-size:13.5px;color:var(--g700);line-height:1.55">{md_to_html(r["text"])}</div></div>'
        recs_html = f"<h3>Priority Recommendations</h3>{items}"

    positives_html = ""
    if data["positives"]:
        items = "".join(f'<li style="margin-bottom:8px;font-size:13.5px;color:var(--g700);line-height:1.55">{md_to_html(p)}</li>' for p in data["positives"])
        positives_html = f'<div class="card card-green" style="margin-top:20px"><h3 style="margin-top:0;color:var(--accept)">Positive Findings</h3><ul style="padding-left:20px;margin:8px 0">{items}</ul></div>'

    json_data = report_json({"type": "strategy-review", "generated": datetime.now().isoformat()[:19],
                             "overall": overall, "provisional": data["provisional"]})
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Strategy Review — {escape(data['title'][:60])}</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{json_data}</script>
  <div class="page">
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Strategy Review</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1 style="max-width:700px">{escape(data['title'] or 'Strategy Review')}</h1>
          <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
            <span class="pill {overall_cls}">{escape(overall or 'Unrated')}{' (provisional)' if data['provisional'] else ''}</span>
            <span class="pill pill-neutral">{escape(data['claim'].get('paper_type', ''))}</span>
            <span class="pill pill-neutral">{escape(data['claim'].get('design', ''))}</span>
            <span class="pill pill-neutral">{escape(data['date'])}</span>
          </div>
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
    </header>

    <section>
      {review_context(data)}
      <h3>Claim Identification</h3>
      {claim_html}
    </section>

    <section style="margin-top:32px">
      {phases_html}
      {sanity_html}
    </section>

    <section style="margin-top:32px">
      {recs_html}
      {positives_html}
    </section>

    <footer class="generated-footer">
      Generated {generated} by clo-author &middot;
      <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
</body>
</html>"""


# ---------- CLI ----------

def cmd_peer_review(args):
    inputs = {}

    for fpath in args.files:
        p = Path(fpath)
        if not p.exists():
            print(f"Warning: {fpath} not found, skipping", file=sys.stderr)
            continue
        text = read_report(p)
        role = referee_role(text, p.stem) or ("editorial" if "editor" in p.stem.lower() else "")
        if not role:
            print(f"Warning: Could not classify {fpath}, skipping", file=sys.stderr)
            continue
        if role in inputs:
            raise ValueError(f"Multiple {role} reports supplied. Select one revision per role.")
        inputs[role] = text

    if not inputs:
        print("Error: Need an editorial decision or referee report.", file=sys.stderr)
        sys.exit(1)

    domain = parse_domain_referee(inputs["domain"]) if "domain" in inputs else None
    methods = parse_methods_referee(inputs["methods"]) if "methods" in inputs else None
    editorial = parse_editorial_decision(inputs.get("editorial", ""))

    html = build_peer_review_html(domain, methods, editorial)

    if args.output:
        out = Path(args.output)
    else:
        first_file = Path(args.files[0])
        date_prefix = re.match(r'(\d{4}-\d{2}-\d{2})', first_file.name)
        prefix = date_prefix.group(1) + "_" if date_prefix else ""
        out = first_file.parent / f"{prefix}peer_review.html"

    return publish_report("Peer review report", out, html, args.output)


# ---------- Quality Gate Parser + Builder ----------

def parse_quality_gate(text, *, root=None):
    data = read_scorecard(text, root=root)
    text = "\n".join(report_lines(text))
    data.update(date=extract_field(text, "Date"), paper=extract_field(text, "Paper"),
                phase=extract_field(text, "Pipeline phase"), gate_requested=extract_field(text, "Gate requested"),
                blocking_details=[], passing=[])

    blocking_section = re.search(r'## Blocking Components\s*\n(.*?)(?=\n## Passing|\n## Recommended|\Z)', text, re.DOTALL)
    if blocking_section:
        for bm in re.finditer(r'### (.+?)\n(.*?)(?=\n### |\Z)', blocking_section.group(1), re.DOTALL):
            data["blocking_details"].append({"title": bm.group(1).strip(), "detail": bm.group(2).strip()})

    passing_section = re.search(r'## Passing Components.*?\n(.*?)(?=\n## Recommended|\n## Escalation|\Z)', text, re.DOTALL)
    if passing_section:
        for pm in re.finditer(r'### (.+?)\n(.*?)(?=\n### |\Z)', passing_section.group(1), re.DOTALL):
            data["passing"].append({"title": pm.group(1).strip(), "detail": pm.group(2).strip()})

    data["action"] = extract_section(text, "Recommended Action")
    data["escalation"] = extract_section(text, "Escalation Log")

    return data


def build_quality_gate_html(data):
    base = find_base_dir()
    css, js = read_local_text(base / "styles.css"), read_local_text(base / "components.js")
    overall = data["overall"]
    result = gate_status(data)
    scorecard = build_quality_panel(data, show_blockers=not data["blocking_details"])
    metadata = "".join(f'<span class="pill pill-neutral">{escape(data[field])}</span>'
                       for field in ("phase", "gate_requested", "date") if data[field])

    blocking_html = ""
    if data["blocking_details"]:
        items = ""
        for b in data["blocking_details"]:
            items += f"""
      <div class="card card-red" style="margin-bottom:12px">
        <div class="collapsible-header open" style="color:var(--reject)">{escape(b['title'])}</div>
        <div class="collapsible-body open" style="font-size:13.5px;color:var(--g700);line-height:1.6">{escape(b['detail'])}</div>
      </div>"""
        blocking_html = f"<h3>Blocking Components</h3>{items}"

    passing_html = ""
    if data["passing"] and result == "PASSED":
        items = ""
        for p in data["passing"]:
            items += f"""
      <div class="card card-green" style="margin-bottom:12px">
        <div class="collapsible-header">{escape(p['title'])}</div>
        <div class="collapsible-body" style="font-size:13px;color:var(--g700);line-height:1.6">{escape(p['detail'])}</div>
      </div>"""
        passing_html = f"<h3>Passing Components</h3>{items}"

    action_html = ""
    if data["action"] and result == "PASSED":
        action_html = f'<div class="alert alert-info" style="margin-top:24px"><strong>Recommended Action</strong><div style="margin-top:6px;font-size:13.5px;line-height:1.6">{escape(data["action"])}</div></div>'

    escalation_html = ""
    if data["escalation"]:
        escalation_html = f'<h3>Escalation Log</h3><div style="font-size:13px;color:var(--g700);line-height:1.6">{escape(data["escalation"])}</div>'

    json_data = report_json({"type": "quality-gate", "generated": datetime.now().isoformat()[:19], "overall": overall, "result": result,
                             "recorded_result": data["recorded_result"], "review_record": data})
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quality Gate — {escape(data['paper'][:60])}</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{json_data}</script>
  <div class="page">
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Quality Gate</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1 style="max-width:700px">{escape(data['paper'] or 'Quality Gate Summary')}</h1>
          <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
            {metadata}
          </div>
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
    </header>

    {scorecard}

    <section style="margin-top:32px">
      {blocking_html}
      {passing_html}
      {action_html}
      {escalation_html}
    </section>

    <footer class="generated-footer">
      Generated {generated} by clo-author &middot;
      <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
</body>
</html>"""


# ---------- Literature Parser + Builder ----------

def parse_literature(text):
    data = {
        "title": "",
        "date": extract_field(text, "Date"),
        "topic": extract_field(text, "Topic"),
        "total": 0,
        "papers": [],
    }

    first_line = text.strip().split("\n")[0]
    m = re.match(r'#\s*Annotated Bibliography[:\s]*(.+)', first_line)
    if m:
        data["title"] = m.group(1).strip()

    data["papers"] = literature_entries(text)
    data["total"] = len(data["papers"])
    data["reported_total"] = extract_field(text, "Papers reviewed")
    return data


def category_short(cat):
    mapping = {
        "Directly Related": "direct",
        "Same Method, Different Context": "same-method",
        "Same Context, Different Method": "same-context",
        "Theoretical Foundations": "theory",
        "Methods Papers": "methods",
    }
    return mapping.get(cat, cat.lower().replace(" ", "-"))


def category_label(cat):
    mapping = {
        "Directly Related": "Direct",
        "Same Method, Different Context": "Same Method",
        "Same Context, Different Method": "Same Context",
        "Theoretical Foundations": "Theory",
        "Methods Papers": "Methods",
    }
    return mapping.get(cat, cat)


def build_literature_html(data):
    css, js = load_base_assets()

    papers = data["papers"]
    total = data["total"] or len(papers)

    categories_present = []
    seen_cats = set()
    for p in papers:
        if p["category"] not in seen_cats:
            categories_present.append(p["category"])
            seen_cats.add(p["category"])

    methods_present = []
    seen_methods = set()
    for p in papers:
        s = p["strategy"].strip()
        if s and s not in seen_methods:
            methods_present.append(s)
            seen_methods.add(s)

    proximities_present = sorted(set(p["proximity"] for p in papers if p["proximity"]))

    cat_counts = {}
    for p in papers:
        cat_counts[p["category"]] = cat_counts.get(p["category"], 0) + 1

    avg_prox = None
    prox_vals = [p["proximity"] for p in papers if p["proximity"]]
    if prox_vals:
        avg_prox = sum(prox_vals) / len(prox_vals)

    stats_html = f"""
    <div class="stats-row">
      <div class="stat-card">
        <div class="stat-number">{total}</div>
        <div class="stat-label">Papers</div>
      </div>"""
    for cat in categories_present:
        stats_html += f"""
      <div class="stat-card">
        <div class="stat-number">{cat_counts.get(cat, 0)}</div>
        <div class="stat-label">{escape(category_label(cat))}</div>
      </div>"""
    stats_html += f"""
      <div class="stat-card">
        <div class="stat-number">{"—" if avg_prox is None else f"{avg_prox:.1f}"}</div>
        <div class="stat-label">Mean of resolved ranks</div>
      </div>
    </div>"""

    filter_html = '<div id="lit-filters" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:12px 0;margin-bottom:16px">'

    filter_html += '<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;width:100%">'
    filter_html += '<span style="font-family:var(--mono);font-size:10px;color:var(--g500);text-transform:uppercase;letter-spacing:0.08em;margin-right:4px">Category</span>'
    for cat in categories_present:
        filter_html += f'<button class="filter-btn" data-filter="{escape(category_short(cat))}" data-group="category">{escape(category_label(cat))}</button>'
    filter_html += '</div>'

    filter_html += '<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;width:100%;margin-top:8px">'
    filter_html += '<span style="font-family:var(--mono);font-size:10px;color:var(--g500);text-transform:uppercase;letter-spacing:0.08em;margin-right:4px">Proximity</span>'
    for prox in proximities_present:
        filter_html += f'<button class="filter-btn" data-filter="{prox}" data-group="proximity">{prox}</button>'
    filter_html += '</div>'

    if methods_present:
        filter_html += '<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;width:100%;margin-top:8px">'
        filter_html += '<span style="font-family:var(--mono);font-size:10px;color:var(--g500);text-transform:uppercase;letter-spacing:0.08em;margin-right:4px">Method</span>'
        for method in methods_present:
            filter_html += f'<button class="filter-btn" data-filter="{escape(method.lower())}" data-group="method">{escape(method)}</button>'
        filter_html += '</div>'

    filter_html += '<div style="display:flex;gap:8px;align-items:center;width:100%;margin-top:10px">'
    filter_html += '<input type="text" class="filter-search" placeholder="Search papers..." id="lit-search">'
    filter_html += '<span id="filter-count" style="font-family:var(--mono);font-size:11px;color:var(--g500);white-space:nowrap"></span>'
    filter_html += '</div>'

    filter_html += '</div>'

    sort_html = """
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:16px">
      <span style="font-family:var(--mono);font-size:10px;color:var(--g500);text-transform:uppercase;letter-spacing:0.08em">Sort</span>
      <button class="filter-btn active" data-sort="proximity">Proximity</button>
      <button class="filter-btn" data-sort="year">Year</button>
      <button class="filter-btn" data-sort="author">Author</button>
    </div>"""

    cards_html = '<div id="paper-list">'
    for p in papers:
        cat_s = category_short(p["category"])
        prox_cls = "pill-accent" if p["proximity"] == 1 else "pill-neutral"
        prox_label = p["proximity_label"] or "Not reported"
        if p["proximity_label"] and p["proximity"] is None:
            prox_label += " (rank unresolved)"
        method_lower = p["strategy"].lower() if p["strategy"] else ""

        body_parts = []
        if p["contribution"]:
            body_parts.append(f'<div style="margin-bottom:10px"><span style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:var(--g500)">Contribution</span><div style="font-size:13.5px;color:var(--g700);line-height:1.55;margin-top:2px">{escape(p["contribution"])}</div></div>')
        if p["finding"]:
            body_parts.append(f'<div style="margin-bottom:10px"><span style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:var(--g500)">Key Finding</span><div style="font-size:13.5px;color:var(--g700);line-height:1.55;margin-top:2px">{escape(p["finding"])}</div></div>')
        if p["relevance"]:
            body_parts.append(f'<div style="margin-bottom:4px"><span style="font-family:var(--mono);font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:var(--olive)">Relevance</span><div style="font-size:13.5px;color:var(--g700);line-height:1.55;margin-top:2px">{escape(p["relevance"])}</div></div>')

        body_html = "".join(body_parts)

        cards_html += f"""
      <div class="card paper-card" data-filterable
           data-category="{escape(cat_s)}"
           data-proximity="{p['proximity'] or ''}"
           data-method="{escape(method_lower)}"
           data-year="{p['year']}"
           data-author="{escape(p['author_only'].lower())}">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
          <div style="flex:1">
            <div style="font-family:var(--serif);font-size:16px;font-weight:500;color:var(--slate);line-height:1.3">{escape(p['author_year'])}</div>
            <div style="font-size:13px;color:var(--g500);margin-top:2px;line-height:1.4">{escape(p['short_title'])}</div>
          </div>
          <button class="copy-btn" data-copy="{escape(p['author_year'])}">Cite</button>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px">
          {"<span class='pill pill-neutral'>" + escape(p['journal']) + "</span>" if p['journal'] else ""}
          <span class="pill {prox_cls}">{escape(prox_label)}</span>
          {"<span class='pill pill-neutral'>" + escape(p['strategy']) + "</span>" if p['strategy'] else ""}
          <span class="pill pill-neutral">{escape(category_label(p['category']))}</span>
        </div>
        <div class="collapsible-header open" style="margin-top:8px">Details</div>
        <div class="collapsible-body open">{body_html}</div>
      </div>"""
    cards_html += '</div>'

    lit_js = """
(function() {
  'use strict';

  var container = document.getElementById('paper-list');
  var filterBar = document.getElementById('lit-filters');
  if (!container || !filterBar) return;

  var cards = function() { return container.querySelectorAll('.paper-card'); };
  var searchInput = document.getElementById('lit-search');
  var counterEl = document.getElementById('filter-count');
  var sortBtns = document.querySelectorAll('[data-sort]');

  function getActiveFilters(group) {
    var vals = [];
    filterBar.querySelectorAll('.filter-btn[data-group="' + group + '"].active').forEach(function(b) {
      vals.push(b.getAttribute('data-filter'));
    });
    return vals;
  }

  function applyAllFilters() {
    var catFilters = getActiveFilters('category');
    var proxFilters = getActiveFilters('proximity');
    var methFilters = getActiveFilters('method');
    var query = searchInput ? searchInput.value.toLowerCase().trim() : '';
    var shown = 0;
    var total = 0;

    cards().forEach(function(card) {
      total++;
      var matchCat = catFilters.length === 0 || catFilters.indexOf(card.getAttribute('data-category')) !== -1;
      var matchProx = proxFilters.length === 0 || proxFilters.indexOf(card.getAttribute('data-proximity')) !== -1;
      var matchMeth = methFilters.length === 0 || methFilters.indexOf(card.getAttribute('data-method')) !== -1;
      var matchSearch = !query || (card.textContent || '').toLowerCase().indexOf(query) !== -1;
      var visible = matchCat && matchProx && matchMeth && matchSearch;
      card.style.display = visible ? '' : 'none';
      if (visible) shown++;
    });

    if (counterEl) counterEl.textContent = 'Showing ' + shown + ' of ' + total;
  }

  filterBar.querySelectorAll('.filter-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      btn.classList.toggle('active');
      applyAllFilters();
    });
  });

  if (searchInput) searchInput.addEventListener('input', applyAllFilters);

  function sortCards(key) {
    var arr = Array.prototype.slice.call(cards());
    arr.sort(function(a, b) {
      if (key === 'proximity') {
        return Number(a.dataset.proximity || Infinity) - Number(b.dataset.proximity || Infinity);
      } else if (key === 'year') {
        return parseInt(b.getAttribute('data-year') || '0') - parseInt(a.getAttribute('data-year') || '0');
      } else if (key === 'author') {
        return (a.getAttribute('data-author') || '').localeCompare(b.getAttribute('data-author') || '');
      }
      return 0;
    });
    arr.forEach(function(card) { container.appendChild(card); });
  }

  sortBtns.forEach(function(btn) {
    btn.addEventListener('click', function() {
      sortBtns.forEach(function(b) { b.classList.remove('active'); });
      btn.classList.add('active');
      sortCards(btn.getAttribute('data-sort'));
    });
  });

  applyAllFilters();
})();
"""

    json_data = report_json({
        "type": "literature",
        "generated": datetime.now().isoformat()[:19],
        "topic": data["topic"],
        "total": total,
        "avg_proximity": round(avg_prox, 2) if avg_prox is not None else None,
    })
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bibliography — {escape(data['title'][:60])}</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{json_data}</script>
  <div class="page">
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Annotated Bibliography</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1 style="max-width:700px">{escape(data['title'] or 'Annotated Bibliography')}</h1>
          <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
            <span class="pill pill-accent">{total} papers</span>
            <span class="pill pill-neutral">{escape(data['date'])}</span>
          </div>
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
      {stats_html}
    </header>

    <section style="margin-top:28px">
      {filter_html}
      {sort_html}
      {cards_html}
    </section>

    <footer class="generated-footer">
      Generated {generated} by clo-author &middot;
      <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
  <script>{lit_js}</script>
</body>
</html>"""


# ---------- CLI ----------

def read_report(path):
    """Open a regular report through its pinned directory. Never follow a substituted link."""
    p = Path(os.path.abspath(path))
    with directory_handle(p.parent) as parent:
        mode = os.stat(p.name, dir_fd=parent, follow_symlinks=False).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("Choose a regular Markdown report")
        fd = os.open(p.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, encoding="utf-8", errors="replace") as report:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("Choose a regular Markdown report")
            return report.read()


def publish_report(label, out, html, explicit, *, create_parent=False):
    published = publish_dashboard(out, html, exact=bool(explicit), create_parent=create_parent)
    print(f"{label}: {published}")
    return published


def single_report(args, label, parse, build):
    p = Path(args.file)
    target = Path(args.output) if args.output else p.with_suffix(".html")
    return publish_report(label, target, build(parse(read_report(p))), args.output,
                          create_parent=parse is parse_literature)


def cmd_code_audit(args):
    return single_report(args, "Code audit report", parse_code_audit, build_code_audit_html)


def cmd_strategy_review(args):
    return single_report(args, "Strategy review report", parse_strategy_review, build_strategy_review_html)


def cmd_quality_gate(args):
    path = Path(os.path.abspath(args.file))
    folders = [p for p in path.parents if p.name.casefold() == "quality_reports"]
    folder = folders[0] if len(folders) == 1 else None
    root = None
    info = file_info(path)
    if (folder and folder.name == "quality_reports" and path.suffix == ".md" and info and info.st_nlink == 1
            and not REFERENCE_DIRS.intersection(p.casefold() for p in path.relative_to(folder).parts[:-1])):
        root = folder.parent
    return single_report(args, "Quality gate report", lambda text: parse_quality_gate(text, root=root),
                         build_quality_gate_html)


def cmd_literature(args):
    return single_report(args, "Literature report", parse_literature, build_literature_html)


def main():
    parser = argparse.ArgumentParser(description="Generate clo-author HTML detail reports")
    sub = parser.add_subparsers(dest="command")

    pr = sub.add_parser("peer-review", help="Combined peer review report")
    pr.add_argument("files", nargs="+", help="Markdown report files (domain, methods, editorial)")
    pr.add_argument("--output", "-o", help="Output HTML file path")

    ca = sub.add_parser("code-audit", help="Code audit report")
    ca.add_argument("file", help="Code audit markdown file")
    ca.add_argument("--output", "-o", help="Output HTML file path")

    sr = sub.add_parser("strategy-review", help="Strategy review report")
    sr.add_argument("file", help="Strategy review markdown file")
    sr.add_argument("--output", "-o", help="Output HTML file path")

    qg = sub.add_parser("quality-gate", help="Quality gate summary report")
    qg.add_argument("file", help="Quality gate summary markdown file")
    qg.add_argument("--output", "-o", help="Output HTML file path")

    lit = sub.add_parser("literature", help="Filterable annotated bibliography")
    lit.add_argument("file", help="Annotated bibliography markdown file")
    lit.add_argument("--output", "-o", help="Output HTML file path")

    args = parser.parse_args()
    commands = {"peer-review": cmd_peer_review, "code-audit": cmd_code_audit,
                "strategy-review": cmd_strategy_review, "quality-gate": cmd_quality_gate,
                "literature": cmd_literature}
    if not args.command:
        parser.print_help()
        return
    try:
        commands[args.command](args)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
