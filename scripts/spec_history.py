#!/usr/bin/env python3
"""Capture specification attempts and compare them with independent CSV indexes.

Run from the project root. Call start before estimation, finish on success or
failure, and decide separately. Check compares identifiers and the presence of
declared logs. It cannot prove execution or find runs absent from all sources.
Exit 0 on append or reconciliation, 1 for gaps, 2 for invalid input or I/O.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import fcntl
import io
import json
import os
import re
import stat
import sys


HISTORY = "spec_history.jsonl"
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
DESIGN = ("timing", "estimand", "model", "sample", "weights", "inference")
TIMINGS = ("before", "after", "unknown")
DECISIONS = ("include", "exclude", "supersede")
COMMON = {"event", "run_id", "utc"}
FIELDS = {
    "start": {"spec_id", *DESIGN, "log"},
    "result": {"estimate", "uncertainty", "n"},
    "failure": {"failure"},
    "decide": {"decision", "reason"},
}


def identifier(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value):
        raise ValueError(f"Invalid identifier {value!r}")
    return value


def relative(name: str) -> list[str]:
    parts = name.split("/")
    if ("\\" in name or any(p.casefold() in ("", ".", "..", ".git") for p in parts)
            or [p.casefold() for p in parts[:2]] == ["data", "mirror"]
            or any(ord(c) < 32 for c in name)):
        raise ValueError(f"Expected a normalized project-relative path: {name!r}")
    return parts


@contextmanager
def regular(name: str, *, append: bool = False, create: bool = False):
    """Pin directory handles during access. Only start may create output/."""
    parts = relative(name)
    parent = os.open(".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for i, part in enumerate(parts[:-1]):
            if create and i == 2:
                try:
                    os.mkdir(part, dir_fd=parent)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        leaf = parts[-1]
        flags = os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= os.O_RDWR | os.O_APPEND if append else os.O_RDONLY
        if create:
            try:
                fd = os.open(leaf, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
            except FileExistsError:
                fd = os.open(leaf, flags, dir_fd=parent)
        else:
            fd = os.open(leaf, flags, dir_fd=parent)
        with os.fdopen(fd, "r+b" if append else "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"Expected a singly linked regular file: {name}")
            yield stream
    finally:
        os.close(parent)


def log_present(name: str) -> bool:
    try:
        with regular(name) as stream:
            return os.fstat(stream.fileno()).st_size > 0
    except FileNotFoundError:
        return False


def validate(event: dict, output: str) -> None:
    if not isinstance(event, dict) or not isinstance(event.get("event"), str):
        raise ValueError("Invalid specification event")
    kind = event["event"]
    if kind not in FIELDS or set(event) != COMMON | FIELDS[kind]:
        raise ValueError(f"Incorrect fields for {kind} event")
    for key, value in event.items():
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ValueError(f"Expected nonblank text for {key}")
    identifier(event["run_id"])
    if datetime.fromisoformat(event["utc"]).tzinfo != timezone.utc:
        raise ValueError("Expected UTC timestamp")
    if kind == "start":
        identifier(event["spec_id"])
        relative(event["log"])
        if event["timing"] not in TIMINGS:
            raise ValueError("Invalid timing relative to outcome inspection")
        if (not event["log"].startswith(output + "/")
                or event["log"].casefold() == (output + "/" + HISTORY).casefold()):
            raise ValueError(f"Use an execution log inside {output}/")
    elif kind == "result":
        if not DECIMAL.fullmatch(event["estimate"]):
            raise ValueError("Expected a finite decimal estimate")
        if not re.fullmatch(r"[1-9][0-9]*", event["n"]):
            raise ValueError("N must be a positive integer")
        uncertainty = event["uncertainty"].strip()
        if re.fullmatch(r"(?:(?:se|ci|std\.? err\.?)\s*[:=]?\s*)?(?:\.|[+-]?inf(?:inity)?|nan|"
                        r"pending|tbd|none|missing|unknown|n/a|not (?:estimated|available|computed))",
                        uncertainty, re.I):
            raise ValueError("Supply the uncertainty measure or explain why it does not apply")
        se = re.fullmatch(r"se\s*[:=]?\s*(" + DECIMAL.pattern + r")", uncertainty, re.I)
        if se and Decimal(se[1]) < 0:
            raise ValueError("Standard errors cannot be negative")
    elif kind == "decide" and event["decision"] not in DECISIONS:
        raise ValueError("Invalid reporting decision")


def apply(event: dict, runs: dict, designs: dict) -> None:
    """Replay the same transition rules on old records and proposed appends."""
    key = event["run_id"]
    kind = event["event"]
    if kind == "start":
        if key in runs:
            raise ValueError(f"Duplicate run ID {key}")
        design = tuple(event[k] for k in DESIGN)
        if designs.setdefault(event["spec_id"], design) != design:
            raise ValueError("Changed specification needs a new spec ID")
        runs[key] = {"start": event}
    elif key not in runs:
        raise ValueError(f"No start for {key}")
    elif kind == "decide":
        if "result" not in runs[key]:
            raise ValueError("Only a successful result can receive a reporting decision")
        runs[key]["decide"] = event
    elif "result" in runs[key] or "failure" in runs[key]:
        raise ValueError(f"Run {key} already finished. Use a new ID for a retry")
    else:
        runs[key][kind] = event


def unique_fields(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate fields in specification history")
    return result


def stata_result(name: str, output: str, run_id: str) -> tuple[str, dict]:
    """Validate one fit from a Stata output file without retyping estimates."""
    if not name.startswith(output + "/") or not name.lower().endswith(".csv"):
        raise ValueError(f"Expected a CSV under {output}/")
    with regular(name) as stream:
        reader = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""), strict=True)
        header = ["run_id", "spec_id", "estimate", "se", "n", "rc"]
        if next(reader, None) != header:
            raise ValueError("Expected Stata CSV header " + ",".join(header))
        row = next(reader, [])
        if len(row) != len(header) or next(reader, None) is not None:
            raise ValueError("Expected exactly one Stata result row with six fields")
    if row[0] != run_id:
        raise ValueError("Stata run_id differs from --run")
    spec = identifier(row[1])
    estimate, se, n, rc = (value.strip(" \t") for value in row[2:])
    if rc != "0":
        if not re.fullmatch(r"[1-9][0-9]*", rc) or any((estimate, se, n)):
            raise ValueError("Expected a positive Stata return code with three blank numeric fields")
        return spec, {"event": "failure", "failure": f"Stata rc={rc}"}
    if not DECIMAL.fullmatch(se) or Decimal(se) < 0:
        raise ValueError("Expected a nonnegative finite standard error")
    return spec, {"event": "result", "estimate": estimate, "uncertainty": "SE " + se, "n": n}


def history(output: str, event: dict | None, expected_spec: str | None = None) -> dict:
    name = output + "/" + HISTORY
    runs, designs = {}, {}
    if event:
        validate(event, output)
        if event["event"] == "start":
            log_present(event["log"])  # Allow a future log, reject unsafe paths.
    try:
        creating = bool(event and event["event"] == "start")
        with regular(name, append=bool(event), create=creating) as stream:
            fcntl.flock(stream, fcntl.LOCK_EX if event else fcntl.LOCK_SH)
            for i, line in enumerate(stream, 1):
                if not line.endswith(b"\n"):
                    raise ValueError(f"Incomplete history line {i}")
                previous = json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields)
                validate(previous, output)
                apply(previous, runs, designs)
            if event:
                apply(event, runs, designs)
                if expected_spec is not None and runs[event["run_id"]]["start"]["spec_id"] != expected_spec:
                    raise ValueError("Stata spec_id differs from the recorded start")
                stream.write((json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
    except FileNotFoundError:
        if event:
            raise
    return runs


def index(name: str, attempts: bool) -> tuple[tuple[int, int], dict]:
    """Read one row per required specification or logged run, ignoring extra columns."""
    key = "run_id" if attempts else "spec_id"
    records = {}
    with regular(name) as stream:
        info = os.fstat(stream.fileno())
        reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""),
                                strict=True)
        labels = reader.fieldnames or []
        if len(labels) != len(set(labels)) or not {key, "spec_id"} <= set(labels):
            raise ValueError(f"Invalid or missing CSV header in {name}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Ragged row in {name}")
            value = identifier(row[key])
            if value in records:
                raise ValueError(f"Duplicate {key} {value} in {name}")
            records[value] = identifier(row["spec_id"])
    return (info.st_dev, info.st_ino), records


def check(args: argparse.Namespace, runs: dict) -> dict:
    missing = [] if runs else ["history"]
    sources, identities = {}, set()
    for label in ("plan", "attempts"):
        name = getattr(args, label)
        if name:
            try:
                identity, sources[label] = index(name, label == "attempts")
                if identity in identities:
                    raise ValueError("Plan and execution index must be distinct files")
                identities.add(identity)
                continue
            except FileNotFoundError:
                pass
        missing.append(label)
    required = set(sources.get("plan", {}))
    recorded = {key: run["start"]["spec_id"] for key, run in runs.items()}
    attempted = sources.get("attempts", {})
    observed = set(recorded.values()) | set(attempted.values())
    completed = {recorded[key] for key, run in runs.items()
                 if "result" in run and run.get("decide", {}).get("decision") != "supersede"}
    gaps = {
        "missing_sources": missing,
        "missing_history": sorted(attempted.keys() - recorded.keys()),
        "unlogged_runs": sorted(recorded.keys() - attempted.keys()) if "attempts" in sources else [],
        "conflicting_runs": sorted(key for key in recorded.keys() & attempted.keys()
                                   if recorded[key] != attempted[key]),
        "missing_logs": sorted(key for key, run in runs.items() if not log_present(run["start"]["log"])),
        "open_runs": sorted(key for key, run in runs.items() if len(run) == 1),
        "undecided_runs": sorted(key for key, run in runs.items() if "result" in run and "decide" not in run),
        "required_pending": sorted(required - completed),
    }
    return {
        "status": "INCOMPLETE" if any(gaps.values()) else "RECONCILED",
        "coverage": "Declared IDs and nonempty logs only. Execution and search completeness unverified.",
        "run_count": len(runs),
        "failed_runs": sorted(key for key, run in runs.items() if "failure" in run),
        "required_not_run": sorted(required - observed) if len(sources) == 2 else None,
        "outside_plan": sorted(observed - required) if "plan" in sources else None,
        "unknown_timing": sorted(key for key, run in runs.items() if run["start"]["timing"] == "unknown"),
        **gaps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="event", required=True)
    for operation in ("start", "finish", "decide", "check"):
        command = modes.add_parser(operation)
        command.add_argument("slug")
        if operation != "check":
            command.add_argument("--run", dest="run_id", required=True)
        if operation == "start":
            command.add_argument("--spec", dest="spec_id", required=True)
            command.add_argument("--timing", choices=TIMINGS, required=True,
                                 help="When this specification was chosen relative to seeing outcomes")
            for field in (*DESIGN[1:], "log"):
                command.add_argument("--" + field, required=True)
        elif operation == "finish":
            result = command.add_mutually_exclusive_group(required=True)
            result.add_argument("--failure")
            result.add_argument("--estimate", help="Use --estimate=-1e-7 for signed exponents")
            result.add_argument("--from-csv", help="Stata CSV with one row of run_id,spec_id,estimate,se,n,rc")
            command.add_argument("--uncertainty")
            command.add_argument("--n")
        elif operation == "decide":
            command.add_argument("--decision", choices=DECISIONS, required=True)
            command.add_argument("--reason", required=True)
        else:
            command.add_argument("--plan", help="CSV of required spec_id values")
            command.add_argument("--attempts", help="Independent CSV of run_id and spec_id pairs")
    args = parser.parse_args()
    try:
        slug = identifier(args.slug)
        if slug.casefold() == "archive":
            raise ValueError("Choose an active exploration")
        output = f"explorations/{slug}/output"
        if args.event == "check":
            report = check(args, history(output, None))
            print(json.dumps(report, indent=2))
            return int(report["status"] != "RECONCILED")
        event = {k: v for k, v in vars(args).items() if v is not None and k != "slug"}
        expected_spec = None
        if args.event == "finish" and args.from_csv is not None:
            if args.uncertainty is not None or args.n is not None:
                raise ValueError("Use --from-csv without manual result fields")
            expected_spec, result = stata_result(event.pop("from_csv"), output, args.run_id)
            event.update(result)
        elif args.event == "finish":
            event["event"] = "failure" if args.failure is not None else "result"
        event["utc"] = datetime.now(timezone.utc).isoformat()
        history(output, event, expected_spec)
        print(json.dumps(event))
        return 0
    except (ValueError, OSError, csv.Error, RecursionError, InvalidOperation) as exc:
        print(f"spec_history: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
