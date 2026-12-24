#!/usr/bin/env python3
"""
Generate a self-contained HTML project dashboard for a clo-author research project.

Scans the project structure — paper sections, data, scripts, quality reports,
bibliography, plans — and produces a single interactive HTML file.

Usage:
    python3 scripts/generate_dashboard.py [--project-root .] [--output project_dashboard.html]
"""

import argparse
import fcntl
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from fnmatch import fnmatch
from html import escape
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.project_layout import load_layout
from framework.quality_gate import REFERENCE_DIRS, assess_gate, display, gate_status, number, parse_quality_gate
from framework.referee_handoff import absolute_local_path
from framework.referee_reports import read_referee, referee_role
from framework.review_records import (
    gate_field, literature_entries, report_lines, review_metadata, review_state, score_value,
)


METADATA_FILES = ("PROJECT.md", "AGENTS.md", "CLAUDE.md")


@contextmanager
def directory_handle(path, *, create=False):
    """Pin each directory without following symlinks, including the output parent."""
    path = absolute_local_path(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for i, part in enumerate(path.parts[1:], 1):
            if part.casefold() == "mirror" and path.parts[i-1].casefold() == "data":
                raise ValueError("The dashboard skips data/mirror")
            if create:
                try:
                    os.mkdir(part, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def local_path(root, relative):
    """Resolve a project-relative name lexically; all actual I/O uses pinned directories."""
    relative = Path(relative)
    path = root
    if relative.is_absolute():
        return None
    for part in relative.parts:
        if part == "..":
            if path == root:
                return None
            path = path.parent
        else:
            if part.casefold() == "mirror" and path.name.casefold() == "data":
                return None
            path = path / part
    return path


def file_info(path):
    if path is None:
        return None
    try:
        with directory_handle(path.parent) as parent:
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            return info if stat.S_ISREG(info.st_mode) else None
    except (OSError, ValueError):
        return None


def read_local_text(path):
    """Read one regular file without opening a substituted link or special file."""
    if path is None:
        return ""
    try:
        with directory_handle(path.parent) as parent:
            before = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(before.st_mode):
                return ""
            fd = os.open(path.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
            with os.fdopen(fd, encoding="utf-8", errors="replace") as stream:
                current = os.fstat(fd)
                return stream.read() if stat.S_ISREG(current.st_mode) and os.path.samestat(before, current) else ""
    except (OSError, ValueError):
        return ""


def local_files(root, relative, pattern="*", recursive=False, on_error=None):
    directory = local_path(root, relative)
    pending = [directory] if directory is not None else []
    files = []
    while pending:
        folder = pending.pop()
        try:
            with directory_handle(folder) as fd, os.scandir(fd) as entries:
                for entry in entries:
                    if entry.is_file(follow_symlinks=False) and fnmatch(entry.name, pattern):
                        files.append(folder / entry.name)
                    elif recursive and entry.is_dir(follow_symlinks=False):
                        pending.append(folder / entry.name)
        except (OSError, ValueError) as exc:
            if on_error:
                on_error(folder, exc)
    return sorted(files)


def find_project_root(start=None):
    """Prefer the nearest PROJECT.md; otherwise use the nearest host entrypoint.

    A nested AGENTS.md may contain directory-specific guidance, so look for the
    shared project marker before falling back to either host's entrypoint.
    """
    start_path = absolute_local_path(start or os.getcwd())
    with directory_handle(start_path):
        pass
    ancestors = (start_path, *start_path.parents)
    for directory in ancestors:
        if file_info(directory / METADATA_FILES[0]):
            return directory
    for directory in ancestors:
        if any(file_info(directory / name) for name in METADATA_FILES[1:]):
            return directory
    return start_path


# ---------- Scanners ----------

def scan_metadata(root):
    """Read PROJECT.md, or AGENTS.md then CLAUDE.md when it is absent.

    Select one source rather than blending missing fields with potentially
    stale generated entrypoints.
    """
    meta = {"title": "", "institution": "", "field": "", "status": {}}
    source = next((p for name in METADATA_FILES if file_info(p := root / name)), None)
    if source is None:
        return meta
    text = read_local_text(source)

    for label, key in (("Project", "title"), ("Institution", "institution"), ("Field", "field")):
        match = re.search(r"^[ \t]*\*\*" + label + r":\*\*[ \t]*([^\r\n]*)", text, re.MULTILINE)
        if match:
            meta[key] = match.group(1).strip().strip("[]")

    # PROJECT.md uses three columns; older host entrypoints may add Description.
    in_status_table = False
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            if in_status_table:
                break
            continue
        cols = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cols[:3] == ["Component", "File", "Status"]:
            in_status_table = True
        elif in_status_table:
            if len(cols) >= 3 and cols[0] and not cols[0].startswith(("-", ":")):
                meta["status"][cols[0]] = {
                    "file": cols[1],
                    "status": cols[2].strip("[]"),
                    "description": cols[3].strip("[]") if len(cols) >= 4 else "",
                }
    return meta


def scan_sections(root):
    """Find paper sections from the configured main source and sections directory."""
    sections = []
    layout = load_layout(root, validate_locations=False)
    main_tex = local_path(root, layout.path(layout.main))

    paths = {}
    for m in re.finditer(r"\\input\{([^}]+)\}", read_local_text(main_tex)):
        name = m[1] if m[1].endswith(".tex") else m[1] + ".tex"
        paths[name] = local_path(root, Path(layout.directory) / name)
    for path in local_files(root, layout.path("sections"), "*.tex"):
        paths.setdefault("sections/" + path.name, path)
    for name, path in paths.items():
        info = file_info(path)
        if info:
            words = len(re.findall(r"\b\w+\b", read_local_text(path)))
            modified = datetime.fromtimestamp(info.st_mtime).strftime("%Y-%m-%d")
            sections.append({"name": path.stem.replace("_", " ").title(), "file": name,
                             "words": words, "modified": modified})
    return sections


def scan_data(root):
    """Scan data/ for raw and cleaned datasets."""
    inventory = {"raw": [], "cleaned": [], "coverage": {}}
    for sub in ("raw", "cleaned"):
        directory = local_path(root, "data/" + sub)
        inventory["coverage"][sub] = "scanned"

        def on_error(path, _error):
            inventory["coverage"][sub] = "unavailable" if path == directory else "partial"

        for f in local_files(root, "data/" + sub, recursive=True, on_error=on_error):
            if f.name == ".gitkeep":
                continue
            info = file_info(f)
            if info is None:
                inventory["coverage"][sub] = "partial"
            else:
                size_kb = info.st_size / 1024
                inventory[sub].append({
                    "name": f.relative_to(directory).as_posix(),
                    "size": f"{size_kb:.0f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB",
                    "modified": datetime.fromtimestamp(info.st_mtime).strftime("%Y-%m-%d"),
                })
    return inventory


def scan_scripts(root):
    """Find analysis scripts in scripts/. Excludes dashboard/report generators."""
    scripts = []
    exts = {".r": "R", ".py": "Python", ".jl": "Julia", ".do": "Stata"}
    skip_names = {"generate_dashboard.py", "generate_html_report.py"}
    for f in local_files(root, "scripts", recursive=True):
        if f.suffix.lower() in exts and f.name not in skip_names:
            lang = exts[f.suffix.lower()]
            rel = str(f.relative_to(root))
            lines = read_local_text(f).split("\n")
            purpose = ""
            for line in lines[:15]:
                stripped = line.strip()
                if stripped.startswith('"""') or stripped.startswith("'''"):
                    continue
                cleaned = stripped.lstrip("#").lstrip("//").lstrip("'").lstrip('"').strip()
                if lang == "Stata" and stripped.startswith("*"):
                    cleaned = stripped.lstrip("*").strip()
                if cleaned and not cleaned.startswith("!") and not cleaned.startswith("library") \
                   and not cleaned.startswith("import") and not cleaned.startswith("env ") \
                   and not cleaned.startswith("usr/") and len(cleaned) > 5:
                    purpose = cleaned[:80]
                    break
            scripts.append({"name": f.name, "path": rel, "lang": lang, "purpose": purpose})
    return scripts


def scan_figures_tables(root):
    """Count figures and tables."""
    layout = load_layout(root, validate_locations=False)
    figs = [f for f in local_files(root, layout.path(layout.figures)) if f.name != ".gitkeep"]
    tabs = local_files(root, layout.path(layout.tables), "*.tex")
    return len(figs), len(tabs)


def scan_bibliography(root):
    """Count bibliography entries."""
    bib = local_path(root, load_layout(root, validate_locations=False).bibliography)
    return len(re.findall(r"@\w+\{", read_local_text(bib)))


def scan_quality_reports(root):
    """Find quality gate summaries, reviews, and extract scores."""
    reports = []
    latest_gate = None
    latest_date = None
    paths = local_files(root, "quality_reports", "*.md", recursive=True)
    dated = [(info.st_mtime_ns, p, info.st_nlink) for p in paths if (info := file_info(p))]
    for stamp, f, links in sorted(dated, reverse=True):
        if f.relative_to(root / "quality_reports").parts[0] == "demo":
            continue
        rel = str(f.relative_to(root))
        mtime = datetime.fromtimestamp(stamp / 10**9).strftime("%Y-%m-%d")
        text = read_local_text(f)

        report_type = "report"
        score = None
        verdict = ""
        provisional = False
        audit = None

        folders = f.relative_to(root / "quality_reports").parts[:-1]
        reference = (REFERENCE_DIRS | {"quality_reports"}).intersection(p.casefold() for p in folders)
        heading = next((line.strip() for line in text.splitlines() if line.strip()), "")
        is_gate = re.match(r"^#\s+Quality Gate\b", heading, re.I) or (
            (not re.match(r"^#\s+", heading) or re.match(r"^#\s+Quality Report\b", heading, re.I))
            and re.match(r"^quality[-_ ]gate(?:[-_ ].*)?$", f.stem, re.I))
        if is_gate and not reference:
            report_type = "quality-gate"
            gate = parse_quality_gate(text, root=root if links == 1 else None)
            score, verdict = gate["overall"], gate_status(gate)
            provisional = gate["provisional"] or verdict in {"STALE", "PENDING", "UNKNOWN"}
            recorded = gate_field("\n".join(report_lines(text)), "Date")
            named_date = re.search(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", f.stem)
            report_date = recorded or (named_date[0] if named_date else "")
            try:
                report_date = date.fromisoformat(report_date).isoformat()
                date_source = "reported date" if recorded else "filename date"
            except ValueError:
                report_date, date_source = mtime, "file modification date"
            rank = (report_date, stamp, rel)
            if latest_date is None or rank > latest_date:
                latest_date = rank
                latest_gate = dict(gate, file=rel, date=report_date, date_source=date_source)
        elif not reference and ("referee" in f.name.lower()
                                or re.search(r"^[ \t]*#[ \t]+.*\breferee report\b", text, re.I | re.M)):
            role = referee_role(text, f.stem)
            report_type = "editorial" if role == "editorial" else "peer-review"
        elif not reference and ("editorial" in f.name.lower() or "Editorial Decision" in text[:100]):
            report_type = "editorial"
        elif "code_audit" in f.name.lower() or "code_review" in f.name.lower() or "Code Audit" in text[:100]:
            report_type = "code-audit"
        elif "strategy_review" in f.name.lower() or "Strategy Review" in text[:200]:
            report_type = "strategy-review"
        elif "session" in f.name.lower() or f.parent.name == "session_logs":
            report_type = "session"
        elif f.parent.name == "plans":
            report_type = "plan"
            m = re.search(r"\*\*Status:\*\*\s*(\w+)", text)
            if m:
                verdict = m.group(1)

        if report_type in {"code-audit", "strategy-review", "peer-review", "editorial"}:
            if report_type == "peer-review":
                metadata = read_referee(text, role)
                audit = metadata["score_audit"]
            else:
                metadata = review_metadata(text, code=report_type == "code-audit")
            score, provisional = metadata["score"], metadata["provisional"]
            key = {"peer-review": "recommendation", "editorial": "decision", "strategy-review": "assessment"}
            verdict = metadata[key[report_type]] if report_type in key else ""
            if metadata["status"]:
                verdict = " · ".join(filter(None, [verdict, metadata["status"]]))
        reports.append({
            "score_audit": audit,
            "aggregate_text": gate["aggregate_text"] if report_type == "quality-gate" else None,
            "provisional": provisional,
            "file": rel,
            "name": f.stem.replace("_", " ").replace("-", " ").title(),
            "type": report_type,
            "date": mtime,
            "score": score,
            "verdict": verdict,
        })

    return reports, latest_gate


def scan_literature(root):
    """Use the same entry boundaries as the detail report, including flat discovery files."""
    paths = local_files(root, "quality_reports/literature", "annotated_bibliography.md", recursive=True)
    for bib in sorted(paths) + sorted(local_files(root, "quality_reports", "lit_review_*.md")):
        text = read_local_text(bib)
        if text:
            papers = literature_entries(text)
            return {"dir": str(bib.parent.relative_to(root)), "count": len(papers), "papers": papers[:10]}
    return None


def scan_plans(root):
    """Find active plans."""
    plans = []
    for f in reversed(local_files(root, "quality_reports/plans", "*.md")):
        text = read_local_text(f)
        info = file_info(f)
        if not info:
            continue
        status = "Unknown"
        m = re.search(r"^\*\*Status:\*\*[ \t]*(.+)$", text, re.I | re.M)
        if not m and text.startswith("---\n"):
            m = re.search(r"^status:[ \t]*(.+)$", text.split("---", 2)[1], re.I | re.M)
        if m:
            status = m.group(1).strip().strip("\"'")
        if status.upper() != "COMPLETED":
            plans.append({
                "name": f.stem.replace("_", " ").replace("-", " ").title(),
                "file": str(f.relative_to(root)),
                "status": status,
                "date": datetime.fromtimestamp(info.st_mtime).strftime("%Y-%m-%d"),
            })
    return plans[:5]


def get_git_activity(root):
    """Get recent git log."""
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "-15", "--format=%h|%ai|%s"],
            capture_output=True, text=True, cwd=root, timeout=5,
        )
        commits = []
        for line in result.stdout.strip().split("\n"):
            if "|" in line:
                parts = line.split("|", 2)
                if len(parts) == 3:
                    commits.append({"hash": parts[0], "date": parts[1][:10], "message": parts[2]})
        return commits
    except Exception:
        return []


# ---------- HTML Builder ----------

def is_placeholder(text):
    return not text or text.startswith("[") or text.startswith("YOUR") or "--" in text


def score_color(score):
    if score is None:
        return "var(--g500)"
    if score >= 90:
        return "var(--accept)"
    if score >= 80:
        return "var(--minor-rev)"
    if score >= 65:
        return "var(--major-rev)"
    return "var(--reject)"


def score_pill_class(score):
    if score is None:
        return "pill-neutral"
    if score >= 90:
        return "pill-accept"
    if score >= 80:
        return "pill-minor"
    if score >= 65:
        return "pill-major"
    return "pill-reject"


def status_pill_class(status):
    s = (status or "").upper()
    if s in ("PASS", "PASSED", "ACCEPT", "ACCEPTED", "COMPLETED"):
        return "pill-pass"
    if s in ("PENDING", "STALE", "WARN", "MINOR", "MINOR REVISIONS", "IN PROGRESS", "DRAFT"):
        return "pill-warn"
    if s in ("FAIL", "FAILED", "REJECT", "REJECTED", "BLOCKED", "MAJOR", "MAJOR REVISIONS"):
        return "pill-fail"
    return "pill-neutral"


def type_pill_class(report_type):
    return {
        "peer-review": "pill-accent",
        "editorial": "pill-accent",
        "code-audit": "pill-r",
        "strategy-review": "pill-warn",
        "quality-gate": "pill-neutral",
        "session": "pill-neutral",
        "plan": "pill-neutral",
    }.get(report_type, "pill-neutral")


def lang_pill_class(lang):
    return {"R": "pill-r", "Python": "pill-python", "Julia": "pill-julia"}.get(lang, "pill-neutral")


def build_header(meta, stats):
    raw_title = meta["title"]
    title = escape(raw_title) if not is_placeholder(raw_title) else "Research Project"
    inst = escape(meta["institution"]) if not is_placeholder(meta["institution"]) else ""
    field = escape(meta["field"]) if not is_placeholder(meta["field"]) else ""

    status_pills = ""
    for comp, info in meta.get("status", {}).items():
        st = info.get("status", "")
        if st and not is_placeholder(st):
            cls = status_pill_class(st)
            status_pills += f'<span class="pill {cls}">{escape(comp)}: {escape(st)}</span> '

    stats_html = ""
    for label, val in stats:
        stats_html += f"""
      <div class="stat-card">
        <div class="stat-number">{val}</div>
        <div class="stat-label">{escape(label)}</div>
      </div>"""

    subtitle_parts = [x for x in [inst, field] if x]
    subtitle = " &middot; ".join(subtitle_parts) if subtitle_parts else ""

    return f"""
    <header style="padding-bottom:24px;border-bottom:1.5px solid var(--g300);margin-bottom:8px">
      <div class="eyebrow">Project Dashboard</div>
      <div class="flex-between" style="align-items:flex-start">
        <div>
          <h1>{title}</h1>
          {"<p style='color:var(--g500);font-size:14px;margin-top:4px'>" + subtitle + "</p>" if subtitle else ""}
        </div>
        <div class="toolbar">
          <button class="toolbar-btn" id="dark-toggle">Dark</button>
          <button class="toolbar-btn" id="print-btn">Print</button>
        </div>
      </div>
      {('<div style="margin-top:12px">' + status_pills + '</div>') if status_pills else ''}
      <div class="stats-row">{stats_html}</div>
    </header>"""


def build_nav():
    links = [
        ("sections", "Sections"), ("data", "Data"), ("code", "Code"),
        ("literature", "Literature"), ("quality", "Quality"),
        ("history", "History"), ("plans", "Plans"),
    ]
    items = "".join(f'<a class="nav-link" href="#{k}">{v}</a>' for k, v in links)
    return f'<nav class="nav-bar">{items}</nav>'


def build_sections_panel(sections):
    if not sections:
        return """
    <section id="sections">
      <h2>Paper Sections</h2>
      <div class="empty-state">
        No sections found yet.<br>
        Add sections to the configured manuscript directory or reference them with <code>\\input{}</code> in its main source.
      </div>
    </section>"""

    total_words = sum(s["words"] for s in sections)
    rows = ""
    for s in sections:
        rows += f"""
        <tr>
          <td style="font-family:var(--serif);font-weight:500;color:var(--slate)">{escape(s['name'])}</td>
          <td><span class="mono" style="font-size:11px;color:var(--g500)">{escape(s['file'])}</span></td>
          <td class="text-right"><span class="mono">{s['words']:,}</span></td>
          <td class="text-right" style="color:var(--g500);font-size:12px">{s['modified']}</td>
        </tr>"""

    return f"""
    <section id="sections">
      <h2>Manuscript &nbsp;<span style="font-family:var(--mono);font-size:13px;color:var(--g500);font-weight:400">{len(sections)} sections &middot; {total_words:,} words</span></h2>
      <table class="report-table">
        <thead><tr><th>Section</th><th>File</th><th class="text-right">Words</th><th class="text-right">Modified</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </section>"""


def build_data_panel(data):
    counts = []
    for folder in ("raw", "cleaned"):
        coverage = data.get("coverage", {}).get(folder, "scanned")
        count = len(data[folder])
        if coverage == "unavailable":
            counts.append(f"{folder} inventory unavailable")
        elif coverage == "partial":
            counts.append(f"{folder}: {count} observed (partial scan)")
        else:
            counts.append(f"{folder}: {count} file" + ("" if count == 1 else "s"))
    inventory = " &middot; ".join(counts)
    rows = ""
    for sub, files in [("raw", data["raw"]), ("cleaned", data["cleaned"])]:
        for f in files:
            rows += f"""
        <tr>
          <td><span class="pill pill-neutral" style="font-size:9px">{sub}</span> &nbsp;{escape(f['name'])}</td>
          <td class="text-right"><span class="mono" style="font-size:12px">{f['size']}</span></td>
          <td class="text-right" style="color:var(--g500);font-size:12px">{f['modified']}</td>
        </tr>"""

    return f"""
    <section id="data">
      <h2>Data inventory</h2>
      <p>{inventory}</p>
      <table class="report-table">
        <thead><tr><th>File</th><th class="text-right">Size</th><th class="text-right">Modified</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </section>"""


def build_code_panel(scripts_list):
    if not scripts_list:
        return """
    <section id="code">
      <h2>Analysis Code</h2>
      <div class="empty-state">
        No analysis scripts found yet.<br>
        Add <code>.py</code>, <code>.do</code>, <code>.R</code>, or <code>.jl</code> files to <code>scripts/</code>.
      </div>
    </section>"""

    rows = ""
    for s in scripts_list:
        lcls = lang_pill_class(s["lang"])
        purpose = escape(s["purpose"]) if s["purpose"] and '"""' not in s["purpose"] else ""
        rows += f"""
        <tr>
          <td style="font-weight:500;color:var(--slate)">{escape(s['name'])}</td>
          <td><span class="pill {lcls}">{s['lang']}</span></td>
          <td style="color:var(--g700);font-size:13px">{purpose}</td>
        </tr>"""

    langs = set(s["lang"] for s in scripts_list)
    lang_str = ", ".join(sorted(langs))
    return f"""
    <section id="code">
      <h2>Analysis Code &nbsp;<span style="font-family:var(--mono);font-size:13px;color:var(--g500);font-weight:400">{len(scripts_list)} scripts &middot; {lang_str}</span></h2>
      <table class="report-table">
        <thead><tr><th>Script</th><th>Lang</th><th>Purpose</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </section>"""


def build_literature_panel(lit):
    if not lit:
        return """
    <section id="literature">
      <h2>Literature</h2>
      <div class="empty-state">
        No literature review found yet.<br>
        Run <code>/discover lit [topic]</code> to search the literature.
      </div>
    </section>"""

    return f"""
    <section id="literature">
      <h2>Literature &nbsp;<span style="font-family:var(--mono);font-size:13px;color:var(--g500);font-weight:400">{lit['count']} papers</span></h2>
      <p style="color:var(--g500);font-size:13px">Source: <span class="mono">{escape(lit['dir'])}</span></p>
      <div class="card" style="text-align:center;color:var(--g700)">
        <p style="font-size:26px;font-family:var(--mono);font-weight:600;color:var(--slate);margin-bottom:4px">{lit['count']}</p>
        <p style="font-size:13px;color:var(--g500);margin-bottom:12px">papers catalogued</p>
        <p style="font-size:13px">Run <code>python3 scripts/generate_html_report.py literature</code> for the full interactive bibliography.</p>
      </div>
    </section>"""


def reported_points(raw, value):
    exact = number(raw)
    if exact is not None:
        return display(exact) + "/100"
    return "Not reported" if value is None else f"{value:g}/100"


def build_quality_panel(gate, show_blockers=True):
    if not gate:
        return '<section id="quality"><h2>Quality scorecard</h2><p>No project gate report found. Readiness is unknown.</p></section>'
    assessment = assess_gate(gate)
    state = assessment["state"]
    score = score_value(gate.get("overall"))
    overall = reported_points(gate.get("aggregate_text"), score)
    notes = []
    if assessment["calculated_aggregate"] is not None:
        qualifier = " (diagnostic only)" if state != "PASSED" else ""
        notes.append(f'<p>Recalculated aggregate {escape(assessment["calculated_aggregate"])}{qualifier}</p>')
    if assessment["reconciliation_required"]:
        notes.append('<p><strong>Reconciliation required</strong></p>')
    if assessment["warnings"]:
        items = "".join(f"<li>{escape(message)}</li>" for message in assessment["warnings"])
        notes.append(f'<div class="alert alert-warning"><strong>Gate checks</strong><ul>{items}</ul></div>')
    source = gate.get("file")
    href = gate.get("href") or (quote(source) if source else "")
    date_label = f' ({escape(gate["date_source"])}, {escape(gate["date"])})' if gate.get("date_source") else ""
    source_link = f'<p>Source: <a href="{escape(href)}">{escape(source)}</a>{date_label}</p>' if source else ""
    decisions = []
    for label in ("Commit", "PR", "Submission"):
        decision = review_state(gate.get("decisions", {}).get(label.lower()))
        if gate.get("requested") == label.lower():
            decision = state
        elif decision == "PASSED":
            decision = gate_status(gate, label.lower())
        decisions.append(f'<tr><td>{label}</td><td><span class="pill {status_pill_class(decision)}">{decision}</span></td></tr>')

    components = []
    for row in gate.get("components", []):
        value = score_value(row.get("score"))
        points = reported_points(row.get("score_text"), value)
        if "referee" in row:
            check = row["referee"]
            calculated = check.get("audit", {}).get("calculated_score")
            points += "<br>Calculated " + (escape(calculated) if calculated is not None else "unavailable")
            if check["score"] is None:
                points += "<br>Withheld"
        if "verification" in row:
            check = row["verification"]
            points += "<br>Report " + escape(check["state"])
            if check["state"] != "MATCHED" or gate.get("version") != "2":
                points += "<br>Withheld"
        weight = score_value(row.get("weight"))
        weight_text = f"{weight:g}%" if weight is not None else "—"
        status = review_state(row.get("status"))
        label = escape(row["name"])
        if row.get("provisional"):
            points += " (provisional)"
        fields = (("revision", "Revision"), ("check", "Check"), ("agent", "Reviewer"),
                  ("verdict", "Verdict"), ("evidence", "Evidence"), ("reason", "Reason"))
        detail = "".join(f"<br><small><strong>{title}</strong> {escape(row[key])}</small>"
                         for key, title in fields if row.get(key))
        style = "pill-neutral" if status == "PASSED" and state != "PASSED" else status_pill_class(status)
        components.append(f'<tr><td>{label}{detail}</td><td>{weight_text}</td><td>{points}</td>'
                          f'<td><span class="pill {style}">{status}</span></td></tr>')
    component_table = ""
    if components:
        component_table = ('<h3>Components</h3><table class="report-table"><thead><tr><th>Component</th>'
                           '<th>Weight</th><th>Reported score</th><th>Recorded state</th></tr></thead>'
                           + '<tbody>' + "".join(components) + '</tbody></table>')
    blockers = ""
    if show_blockers and gate.get("blocking"):
        items = "".join(f"<li>{escape(message)}</li>" for message in gate["blocking"])
        blockers = f'<div class="alert alert-danger"><strong>Blocking issues</strong><ul>{items}</ul></div>'
    recorded = escape(gate.get("recorded_result") or "Not reported")
    checked = " · ".join(escape(gate[key]) for key in ("scope", "revision") if gate.get(key))
    if gate.get("provisional") or (score is not None and state in {"PENDING", "STALE"}):
        overall += " (provisional)"
    limits = ""
    if gate.get("requested") == "submission":
        limits = ("<p>The checker reads the referee and verification reports. Independently inspect "
                  "other component files, run logs, exclusions and the actual reproduced results.</p>")
    return f"""
    <section id="quality">
      <h2>Quality scorecard &nbsp;<span class="pill {status_pill_class(state)}">{state}</span></h2>
      <p>Recorded decision <strong>{recorded}</strong>{' · ' + checked if checked else ''}</p>
      <p>Reported weighted aggregate: {overall}</p>
      {''.join(notes)}
      {limits}
      <p>Checked for the recorded revision. Verify the current artifacts and other reviews independently.
        Run <code>framework.quality_gate</code> before claiming submission readiness.</p>
      <table class="report-table"><thead><tr><th>Gate</th><th>Decision</th></tr></thead>
        <tbody>{"".join(decisions)}</tbody></table>
      {component_table}{blockers}{source_link}
    </section>"""


def referee_details(audit):
    """Present the same arithmetic and qualifications in both HTML views."""
    score = audit["score"]
    final = f'{score}/100' if score is not None else f'withheld · {audit["state"]}'
    severity = "pill-neutral" if score is None else score_pill_class(Decimal(score))
    role = audit["role"].title() or "Unidentified"
    revision = audit["revision"]
    title = f"{role} referee" + (f" · {revision}" if revision else "")
    labels = [f'<strong>{escape(title)}</strong>',
              f'<span class="pill {severity}" style="white-space:normal">Final score {escape(final)}</span>']
    if audit["reconciliation_required"]:
        labels.append('<span class="pill pill-warn">Reconciliation required</span>')

    numbers = []
    for key, label in (("reported", "Reported"), ("subtotal", "Subtotal")):
        for raw in audit[key]:
            details = audit["comparisons"].get(key)
            value = details["value"] if details else raw or "Missing"
            if details and details["difference"] != "0":
                delta = details["difference"]
                value += f' ({"+" if not delta.startswith("-") else ""}{delta} vs calculated)'
            numbers.append(f"{label} {value}")
    if audit["calculated_score"] is not None:
        numbers.append("Calculated " + audit["calculated_score"])
    notes = list(audit["warnings"])
    if any(c["consequential"] for c in audit["comparisons"].values()):
        notes = [w for w in notes if not w.startswith(("Reconcile reported ", "Reconcile subtotal "))]
        notes.append("A printed total crosses a recommendation boundary. Reconcile it with the referee before use.")
    for key, label in (("pending_checks", "Pending checks"), ("blocking_findings", "Blocking findings"),
                       ("exclusions", "Exclusions"), ("legacy_limits", "Pending or excluded")):
        if audit.get(key) and audit[key].lower() not in ("none", "none."):
            notes.append(label + " — " + audit[key])
    rows = "".join(f"<li>{escape(note)}</li>" for note in notes)
    return f"""
      <div style="margin:12px 0;padding-left:14px;border-left:3px solid var(--oat);overflow-wrap:anywhere">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">{' '.join(labels)}</div>
        <div style="color:var(--g700);font-size:13px;margin-top:4px">{escape(' · '.join(numbers))}</div>
        {'<ul style="font-size:13px;margin:6px 0 0 18px">' + rows + '</ul>' if rows else ''}
      </div>"""


def build_history_panel(reports):
    reviews = [r for r in reports if r["type"] not in ("plan",)]
    if not reviews:
        return """
    <section id="history">
      <h2>Review History</h2>
      <div class="empty-state">No reviews or sessions logged yet.</div>
    </section>"""

    items = ""
    for index, r in enumerate(reviews):
        audit = r.get("score_audit")
        if index >= 15 and not audit:
            continue
        tcls = type_pill_class(r["type"])
        score_str = ""
        exact = number(r.get("aggregate_text"))
        if not audit and (r["score"] is not None or exact is not None):
            qualifier = " (provisional)" if r.get("provisional") else ""
            if r["type"] == "quality-gate":
                qualifier = " (recorded)" + qualifier
            scls = "pill-neutral" if qualifier or r["type"] == "quality-gate" else score_pill_class(r["score"])
            value = display(exact) if exact is not None else f'{r["score"]:g}'
            score_str = f' <span class="pill {scls}">{value}{qualifier}</span>'
        verdict_str = ""
        if r["verdict"]:
            qualifier = " (provisional)" if r.get("provisional") and not score_str and not audit else ""
            if audit:
                qualifier = " (referee recommendation)"
            verdict_str = f' <span style="color:var(--g500);font-size:12px">&mdash; {escape(r["verdict"])}{qualifier}</span>'

        type_label = r["type"].replace("-", " ").title()
        file_link = r.get("href") or quote(r.get("file", ""))
        title_html = f'<a href="{escape(file_link)}" style="color:var(--slate);text-decoration:none">{escape(r["name"])}</a>' if file_link else escape(r["name"])
        items += f"""
      <div class="timeline-item">
        <div class="timeline-date">{r['date']}</div>
        <div class="timeline-title">{title_html}</div>
        <div>
          <span class="pill {tcls}">{escape(type_label)}</span>{score_str}{verdict_str}
        </div>
        {referee_details(audit) if audit else ""}
      </div>"""

    return f"""
    <section id="history">
      <h2>History &nbsp;<span style="font-family:var(--mono);font-size:13px;color:var(--g500);font-weight:400">{len(reviews)} entries</span></h2>
      <div class="timeline">{items}</div>
    </section>"""


def build_plans_panel(plans):
    if not plans:
        return """
    <section id="plans">
      <h2>Active Plans</h2>
      <div class="empty-state">
        No active plans.<br>
        Run <code>/strategize</code> or enter plan mode to create one.
      </div>
    </section>"""

    cards = ""
    for p in plans:
        scls = status_pill_class(p["status"])
        cards += f"""
      <div class="card">
        <div class="flex-between" style="margin-bottom:4px">
          <span style="font-family:var(--serif);font-weight:500;color:var(--slate);font-size:15px">{escape(p['name'])}</span>
          <span class="pill {scls}">{escape(p['status'])}</span>
        </div>
        <div style="font-family:var(--mono);font-size:11px;color:var(--g500)">{p['date']} &middot; {escape(p['file'])}</div>
      </div>"""

    return f"""
    <section id="plans">
      <h2>Active Plans &nbsp;<span style="font-family:var(--mono);font-size:13px;color:var(--g500);font-weight:400">{len(plans)}</span></h2>
      {cards}
    </section>"""


def build_dashboard(root, output_dir=None):
    """Assemble the full dashboard HTML."""
    meta = scan_metadata(root)
    sections = scan_sections(root)
    data = scan_data(root)
    scripts_list = scan_scripts(root)
    n_figs, n_tabs = scan_figures_tables(root)
    n_bib = scan_bibliography(root)
    reports, gate = scan_quality_reports(root)
    for item in reports + ([gate] if gate else []):
        item["href"] = quote(os.path.relpath(root / item["file"], start=output_dir or root))
    lit = scan_literature(root)
    plans = scan_plans(root)

    stats = [
        ("sections", str(len(sections))),
        ("scripts", str(len(scripts_list))),
        ("references", str(n_bib)),
        ("figures", str(n_figs)),
        ("tables", str(n_tabs)),
    ]

    # Load base CSS and JS
    base_dir = Path(__file__).resolve().parent.parent / "templates" / "html" / "base"
    css = read_local_text(base_dir / "styles.css")
    js = read_local_text(base_dir / "components.js")

    # Build JSON data block
    dashboard_data = {
        "type": "dashboard",
        "generated": datetime.now().isoformat()[:19],
        "project": meta["title"],
        "sections": len(sections),
        "scripts": len(scripts_list),
        "references": n_bib,
        "figures": n_figs,
        "tables": n_tabs,
        "overall_score": gate["overall"] if gate else None,
        "gate_result": gate_status(gate) if gate else None,
        "recorded_result": gate.get("recorded_result") if gate else None,
        "review_record": gate,
        "referee_scores": {r["file"]: r["score_audit"] for r in reports if r["score_audit"]},
    }

    panels = [
        build_header(meta, stats),
        build_nav(),
        build_sections_panel(sections),
        build_data_panel(data),
        build_code_panel(scripts_list),
        build_literature_panel(lit),
        build_quality_panel(gate),
        build_history_panel(reports),
        build_plans_panel(plans),
    ]

    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    body = "\n".join(panels)
    encoded_data = json.dumps(dashboard_data).replace("<", "\\u003c")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(meta['title'] or 'Project Dashboard')} — Dashboard</title>
  <style>{css}</style>
</head>
<body>
  <script type="application/json" id="report-data">{encoded_data}</script>
  <div class="page">
    {body}
    <footer class="generated-footer">
      Generated {generated} by clo-author &middot; <a href="https://github.com/hugosantanna/clo-author">github.com/hugosantanna/clo-author</a>
    </footer>
  </div>
  <script>{js}</script>
</body>
</html>"""


# Only the generator's two clock fields vary between otherwise identical renders.
RENDER_STAMPS = re.compile(
    rb'(<script type="application/json" id="report-data">\{"type": "(?:dashboard|quality-gate|peer-review|strategy-review|code-audit|literature)", "generated": ")'
    rb'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d|(<footer class="generated-footer">\s*Generated )\d{4}-\d\d-\d\d \d\d:\d\d'
)


def same_page(parent, name, page):
    info = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != len(page):
        return False
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
    except PermissionError:
        return False
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or not os.path.samestat(info, opened):
            return False
        existing = stream.read(len(page) + 1)
    return RENDER_STAMPS.sub(rb"\1\2", existing) == RENDER_STAMPS.sub(rb"\1\2", page)


def publish_dashboard(output, html, exact=False, *, create_parent=False):
    """Publish complete HTML without replacing any existing directory entry."""
    output = absolute_local_path(output)
    if any(a.casefold() == "data" and b.casefold() in {"raw", "mirror"} for a, b in zip(output.parts, output.parts[1:])):
        raise ValueError("Choose an HTML output outside protected data directories")
    page = html.encode("utf-8")
    with directory_handle(output.parent, create=create_parent) as parent:
        tmp = ".clo-dashboard-" + secrets.token_hex(12)
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(page)
                stream.flush()
                os.fsync(stream.fileno())
            # Keep simultaneous refreshes from mistaking the other writer's
            # temporary hard link for an unrelated, occupied preview.
            deadline = time.monotonic() + 2
            while True:
                try:
                    fcntl.flock(parent, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Dashboard output directory is busy. Retry the refresh.")
                    time.sleep(0.01)
            number = 0
            candidate = output.name
            while True:
                try:
                    os.link(tmp, candidate, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
                    return output.with_name(candidate)
                except FileExistsError:
                    if same_page(parent, candidate, page):
                        return output.with_name(candidate)
                    if exact:
                        raise ValueError(f"Existing output preserved: {output}. Choose a new --output path.")
                    number += 1
                    suffix = ".preview" if number == 1 else f".preview-{number}"
                    candidate = output.stem + suffix + output.suffix
        finally:
            os.unlink(tmp, dir_fd=parent)


def main():
    parser = argparse.ArgumentParser(description="Generate a project dashboard, preserving existing HTML")
    parser.add_argument("--project-root", default=".", help="Project root directory")
    parser.add_argument("--output", help="Exact output path. An occupied path with different content is preserved.")
    args = parser.parse_args()
    try:
        root = find_project_root(args.project_root)
        output = Path(args.output) if args.output else root / "project_dashboard.html"
        published = publish_dashboard(output, build_dashboard(root, output.parent), exact=args.output is not None)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Dashboard: {exc}\n")
    print(f"Dashboard: {published}")


if __name__ == "__main__":
    main()
