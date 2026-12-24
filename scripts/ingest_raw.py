#!/usr/bin/env python3
"""Append one registered input to data/raw/ without replacing any existing file.

add SOURCE TARGET --source-id ID --source-url URL --origin TYPE --description TEXT --license TEXT

TARGET is relative to data/raw/. The source is read, never modified. The existing
SOURCES.md receives the input's provenance and the checksum of the bytes copied.
This utility records provenance; it does not supply authorization or infer data.
Exit codes: 0 success; 1 refused/I/O error; 2 CLI error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

# Load our adjacent implementation explicitly; import has no filesystem mutations.
_SPEC = importlib.util.spec_from_file_location("clo_protected_operations", Path(__file__).with_name("promote.py"))
_ops = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_ops)
ROOT = Path(__file__).resolve().parents[1]
COLUMNS = ["source", "origin", "path", "acquired", "sha256 (raw files)", "license / access", "note", "source URL"]
ORIGINS = ("download", "manual", "restricted", "unknown")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", allow_abbrev=False)
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--source-id", required=True)
    p.add_argument("--source-url", required=True)
    p.add_argument("--origin", choices=ORIGINS, help="acquisition method, independent of the locator")
    p.add_argument("--description", required=True)
    p.add_argument("--license", required=True)
    a = ap.parse_args(argv)
    for field in ("source_id", "source_url", "description", "license"):
        if not getattr(a, field).strip():
            ap.error("--" + field.replace("_", "-") + " must be nonempty")
    if not urlparse(a.source_url).scheme:
        ap.error("--source-url must include a URL scheme")
    # Earlier guidance recorded origin explicitly at the start of the description.
    legacy = re.match(r"^\s*origin\s*=\s*([\w-]+)\b", a.description, re.I)
    if legacy:
        stated = legacy[1].lower()
        if stated not in ORIGINS or (a.origin and a.origin != stated):
            ap.error("invalid or conflicting origin in description")
        a.origin = stated
    a.origin = a.origin or "unknown"
    return a


def describe_operation(argv, root=ROOT):
    """Pure scope validation; argv excludes the interpreter/script.

    Temporary files stay in final destination parents. Authorization is separate.
    An existing ledger and complete registration metadata are required.
    """
    root = _ops.root_path(root)
    a = parse_args(argv)
    source = Path(a.source)
    if not source.is_absolute():
        source = root / _ops.relative_path(a.source)
    _ops.validate_path(source, regular=True, missing=False)
    target = root / "data/raw" / _ops.relative_path(a.target)
    ledger = root / "data/SOURCES.md"
    lock = root / "data/.ingest-raw.lock"
    _ops.validate_path(target, regular=True)
    if target.exists():
        raise _ops.Refused("raw destination already exists; inputs are append-only")
    _ops.validate_path(ledger, regular=True, missing=False)
    _ops.validate_path(lock, regular=True)
    return {"command": "add", "reads": [str(source), str(ledger)],
            "writes": [str(target), str(ledger), str(lock)]}


def main(argv=None, *, root=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    a = parse_args(argv)
    try:
        actual_root = _ops.root_path(ROOT if root is None else root)
        description = describe_operation(argv, actual_root)
        source, ledger = map(Path, description["reads"])
        target, _, lock = map(Path, description["writes"])
        with _ops.operation_lock(lock):
            # Repeat preflight under the lock before creating directories or staging.
            describe_operation(argv, actual_root)
            original = _ops.read_bytes(ledger)
            original.decode("utf-8")
            with _ops.directory_fd(target.parent, create=True) as parent:
                staged, digest = _ops.stage_source(parent, source)
                try:
                    cells = [a.source_id, a.origin, target.relative_to(actual_root).as_posix(),
                             dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), digest,
                             a.license, a.description, a.source_url]
                    content = _ops.append_record(original, COLUMNS, cells)
                    _ops.commit_pair(target, ledger, content, staged=staged, parent=parent)
                finally:
                    try:
                        os.unlink(staged, dir_fd=parent)
                    except FileNotFoundError:
                        pass
        print("ingested " + target.relative_to(actual_root).as_posix() + "\nsha256 " + digest + "\nregistered " + a.source_id + " in data/SOURCES.md")
        return 0
    except (_ops.Refused, OSError, UnicodeError) as error:
        print("refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
