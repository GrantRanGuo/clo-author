#!/usr/bin/env python3
"""
promote.py -- PI-controlled promotion of exploration outputs into the manuscript.

Explorations are the record; the manuscript is the claim. Nothing enters
manuscript/tables/ or manuscript/figures/ except through this script, which
COPIES the artifact and records its SHA-256 in manuscript/PROMOTIONS.md.

Usage
  scripts/promote.py add <source> --reason "..." [--as <target>] [--script <path>] [--force]
  scripts/promote.py revoke <target> [--reason "..."]
  scripts/promote.py verify [--strict]
  scripts/promote.py list

  <source>  path under explorations/, e.g. explorations/main-analysis/output/tables/reg_main.tex
  <target>  path relative to manuscript/, e.g. tables/reg_main.tex or figures/estimation/coefplot.pdf
            (default: tables/<basename> for .tex, figures/<basename> for .pdf/.png/.jpg/.svg)

Exit codes: 0 ok, 1 verification failure / refused, 2 usage error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "manuscript"
EXPLORATIONS = ROOT / "explorations"
LEDGER = MANUSCRIPT / "PROMOTIONS.md"
PROMOTABLE_DIRS = ("tables", "figures")
FIGURE_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".svg"}
TABLE_EXT = {".tex"}

COLUMNS = ["date", "status", "target", "source", "script", "commit", "sha256", "reason"]
HEADER = f"""# Promotions Ledger

Every file in `manuscript/tables/` and `manuscript/figures/` must have an **active** row here.
Rows are appended by `scripts/promote.py` (invoked via `/promote`) -- the PI's decision to move a
result from `explorations/` into the manuscript. See `.claude/rules/explorations.md`.

- **status:** `active` (file present, hash must match) or `revoked` (file removed)
- **sha256:** checksum of the promoted file at promotion time; `promote.py verify` re-checks it
- **script / commit:** what produced the source and the repo commit at promotion (`+dirty` = uncommitted changes)

| {' | '.join(COLUMNS)} |
|{'|'.join(['---'] * len(COLUMNS))}|
"""


# ------------------------------------------------------------------ helpers ---
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout.strip()
        return sha + ("+dirty" if dirty else "")
    except Exception:
        return "no-commit"


def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").strip()


def rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def load_rows() -> list[dict]:
    if not LEDGER.exists():
        return []
    rows = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) != len(COLUMNS) or cells[0] in ("date", "---") or set(cells[0]) <= {"-"}:
            continue
        rows.append(dict(zip(COLUMNS, [c.replace("\\|", "|") for c in cells])))
    return rows


def append_row(row: dict) -> None:
    if not LEDGER.exists():
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(HEADER, encoding="utf-8")
    line = "| " + " | ".join(esc(str(row.get(c, ""))) for c in COLUMNS) + " |\n"
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(line)


def rewrite_rows(rows: list[dict]) -> None:
    body = "".join("| " + " | ".join(esc(str(r.get(c, ""))) for c in COLUMNS) + " |\n" for r in rows)
    LEDGER.write_text(HEADER + body, encoding="utf-8")


def active_by_target(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:                      # later rows win
        if r["status"] == "active":
            out[r["target"]] = r
        elif r["status"] == "revoked":
            out.pop(r["target"], None)
    return out


def default_target(src: Path) -> str:
    ext = src.suffix.lower()
    if ext in TABLE_EXT:
        return f"tables/{src.name}"
    if ext in FIGURE_EXT:
        return f"figures/{src.name}"
    raise SystemExit(f"error: cannot infer target for '{src.name}' (not .tex or an image); pass --as tables/... or figures/...")


def check_target(target: str) -> str:
    target = target.strip().lstrip("./")
    if target.startswith("manuscript/"):
        target = target[len("manuscript/"):]
    top = target.split("/", 1)[0]
    if top not in PROMOTABLE_DIRS or "/" not in target:
        raise SystemExit(f"error: target must be under tables/ or figures/ (got '{target}')")
    if ".." in Path(target).parts:
        raise SystemExit("error: target may not contain '..'")
    return target


# ----------------------------------------------------------------- commands ---
def cmd_add(a: argparse.Namespace) -> int:
    src = Path(a.source)
    if not src.is_absolute():
        src = ROOT / src
    if not src.is_file():
        raise SystemExit(f"error: source not found: {a.source}")
    src_rel = rel(src)
    if not src_rel.startswith("explorations/"):
        raise SystemExit(f"error: source must live under explorations/ (got {src_rel}). "
                         "Move the artifact into an exploration's output/ folder first.")
    target = check_target(a.as_ or default_target(src))
    dst = MANUSCRIPT / target
    digest = sha256(src)

    rows = load_rows()
    current = active_by_target(rows).get(target)
    if dst.exists():
        if current and sha256(dst) == digest:
            print(f"already promoted and identical: manuscript/{target}  (sha256 {digest[:12]}...)")
            return 0
        if not a.force:
            who = f"promoted {current['date']} from {current['source']}" if current else "NOT in the ledger"
            raise SystemExit(f"refused: manuscript/{target} exists ({who}) and differs. "
                             "Re-run with --force to replace it (a new ledger row is written).")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    row = {
        "date": dt.date.today().isoformat(),
        "status": "active",
        "target": target,
        "source": src_rel,
        "script": a.script or (current["script"] if current else ""),
        "commit": git_commit(),
        "sha256": digest,
        "reason": a.reason,
    }
    append_row(row)
    print(f"promoted  {src_rel}\n      ->  manuscript/{target}\n   sha256  {digest}\n   ledger  manuscript/PROMOTIONS.md (+1 row)")
    if not row["script"]:
        print("   note    no --script given; add the producing script path so the claim-source map can cite it")
    return 0


def cmd_revoke(a: argparse.Namespace) -> int:
    target = check_target(a.target)
    rows = load_rows()
    current = active_by_target(rows).get(target)
    dst = MANUSCRIPT / target
    if not current and not dst.exists():
        raise SystemExit(f"error: manuscript/{target} is neither present nor in the ledger")
    if dst.exists():
        dst.unlink()
    append_row({
        "date": dt.date.today().isoformat(), "status": "revoked", "target": target,
        "source": current["source"] if current else "", "script": current["script"] if current else "",
        "commit": git_commit(), "sha256": current["sha256"] if current else "",
        "reason": a.reason or "revoked",
    })
    print(f"revoked   manuscript/{target}  (file removed, ledger row added)")
    return 0


def cmd_verify(a: argparse.Namespace) -> int:
    rows = load_rows()
    active = active_by_target(rows)
    problems: list[str] = []
    warnings: list[str] = []

    # 1) every active row -> file exists and hash matches
    for target, r in sorted(active.items()):
        dst = MANUSCRIPT / target
        if not dst.exists():
            problems.append(f"MISSING   manuscript/{target}  (active row dated {r['date']}, file absent)")
            continue
        if sha256(dst) != r["sha256"]:
            problems.append(f"MODIFIED  manuscript/{target}  (hash differs from ledger -- edited outside /promote)")
        src = ROOT / r["source"]
        if not src.exists():
            warnings.append(f"NO-SOURCE manuscript/{target}  (source {r['source']} no longer exists)")
        elif sha256(src) != r["sha256"]:
            warnings.append(f"STALE     manuscript/{target}  (source {r['source']} has changed since promotion -- re-promote or ignore deliberately)")
        if not r["script"]:
            warnings.append(f"NO-SCRIPT manuscript/{target}  (ledger row has no producing script)")

    # 2) every file present -> has an active row
    for d in PROMOTABLE_DIRS:
        base = MANUSCRIPT / d
        if not base.is_dir():
            continue
        for f in sorted(p for p in base.rglob("*") if p.is_file() and p.name not in (".gitkeep", ".DS_Store")):
            t = str(f.relative_to(MANUSCRIPT))
            if t not in active:
                problems.append(f"UNLEDGERED manuscript/{t}  (present but never promoted -- remove it or promote it)")

    for p in problems:
        print("FAIL  " + p)
    for w in warnings:
        print("WARN  " + w)
    n_ok = len(active) - sum(1 for p in problems if not p.startswith("UNLEDGERED"))
    print(f"\npromotions: {len(active)} active, {len(problems)} failure(s), {len(warnings)} warning(s)")
    if problems:
        return 1
    if a.strict and warnings:
        return 1
    return 0


def cmd_list(a: argparse.Namespace) -> int:
    rows = load_rows()
    active = active_by_target(rows)
    if not active:
        print("no active promotions")
        return 0
    w = max(len(t) for t in active)
    for t, r in sorted(active.items()):
        print(f"{r['date']}  {t.ljust(w)}  <- {r['source']}  [{r['sha256'][:10]}]  {r['reason']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="promote.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", help="copy an exploration artifact into manuscript/ and record it")
    p.add_argument("source")
    p.add_argument("--as", dest="as_", help="target relative to manuscript/ (tables/... or figures/...)")
    p.add_argument("--reason", required=True, help="PI's one-line reason (recorded in the ledger)")
    p.add_argument("--script", help="path of the script that produced the source")
    p.add_argument("--force", action="store_true", help="replace an existing, different target")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("revoke", help="remove a promoted file and mark its row revoked")
    p.add_argument("target")
    p.add_argument("--reason")
    p.set_defaults(fn=cmd_revoke)
    p = sub.add_parser("verify", help="check ledger <-> files <-> sources")
    p.add_argument("--strict", action="store_true", help="warnings also fail")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("list", help="list active promotions")
    p.set_defaults(fn=cmd_list)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 1
        raise


if __name__ == "__main__":
    sys.exit(main())
