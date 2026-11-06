#!/usr/bin/env python3
"""Versioned explanation evidence and advisory, declared-file checks (Python 3.9+).

No discovery, analysis execution, grading, or readiness gate. Hashes describe
bytes read at capture time, not the inputs of a verified research run.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import uuid


REPORTS = "quality_reports/explainers"
EVIDENCE_ROLES = frozenset(("helper", "input", "config", "specification", "log",
                            "output", "provenance", "other"))
COVERAGE = "Declared files only; execution and complete dependency coverage are unverified."


class EvidenceError(Exception):
    """Invalid record, unsafe path, or unavailable required input."""


def relative(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise EvidenceError("Expected a normalized project-relative path")
    parts = value.split("/")
    if any(p in ("", ".", "..", ".git") for p in parts) or any(ord(c) < 32 for c in value):
        raise EvidenceError("Unsafe or non-normalized path: " + value)
    if PurePosixPath(value).is_absolute():
        raise EvidenceError("Absolute paths are not supported: " + value)
    return value


def project_root(value):
    path = Path(os.path.abspath(os.path.expanduser(str(value))))
    for part in (path, *path.parents):
        if part.is_symlink() and str(part) not in ("/tmp", "/var"):
            raise EvidenceError("Symlink project root/ancestor: " + str(part))
    path = path.resolve()
    if not path.is_dir():
        raise EvidenceError("Project root must be a directory")
    return path


def safe_path(root, name):
    path = root
    for part in relative(name).split("/"):
        path = path / part
        if path.is_symlink():
            raise EvidenceError("Symlink paths are not supported: " + name)
    return path


def report_path(root, name):
    relative(name)
    if not name.startswith(REPORTS + "/"):
        raise EvidenceError("Record must be under " + REPORTS + "/")
    return safe_path(root, name)


def file_bytes(root, name):
    path = safe_path(root, name)
    if not stat.S_ISREG(path.stat().st_mode):
        raise EvidenceError("Not a regular file: " + name)
    with path.open("rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise EvidenceError("Not a regular file: " + name)
        return stream.read()


def snapshot(root, name, role):
    path = safe_path(root, name)
    try:
        # Check type before opening, including FIFOs and devices.
        if not stat.S_ISREG(path.stat().st_mode):
            raise EvidenceError("Not a regular file: " + name)
        sha = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block)
                size += len(block)
            after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise EvidenceError("File changed while hashing: " + name)
        return {"role": role, "path": name, "sha256": sha.hexdigest(), "bytes": size}
    except FileNotFoundError:
        return {"role": role, "path": name, "sha256": None, "bytes": None}


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(label + " must be nonempty text")
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def load_record(root, name, script):
    report_path(root, name)
    record = json.loads(file_bytes(root, name), object_pairs_hook=unique_object)
    if not isinstance(record, dict) or type(record.get("schema_version")) is not int or record["schema_version"] != 1:
        raise EvidenceError("Unsupported evidence record schema")
    if record.get("script") != relative(script):
        raise EvidenceError("Record belongs to another script")
    nonempty(record.get("captured_at"), "captured_at")
    run = record.get("run_context")
    if run is not None:
        nonempty(run, "run_context")
    unknowns = record.get("unknowns")
    if not isinstance(unknowns, list):
        raise EvidenceError("unknowns must be an explicit list")
    for item in unknowns:
        nonempty(item, "unknown")
    artifacts = record.get("artifacts")
    if not isinstance(artifacts, list) or len(artifacts) < 2:
        raise EvidenceError("Script and explanation evidence are required")
    paths = set()
    for item in artifacts:
        if not isinstance(item, dict) or not isinstance(item.get("role"), str) or item["role"] not in EVIDENCE_ROLES | {"script", "explanation"}:
            raise EvidenceError("Invalid artifact role")
        path = relative(item.get("path"))
        if path in paths:
            raise EvidenceError("Duplicate artifact path: " + path)
        paths.add(path)
        sha, size = item.get("sha256"), item.get("bytes")
        if sha is None and size is None and item["role"] in EVIDENCE_ROLES:
            continue
        if not isinstance(sha, str) or re.fullmatch(r"[0-9a-f]{64}", sha) is None or type(size) is not int or size < 0:
            raise EvidenceError("Invalid artifact hash or byte count: " + path)
    scripts = [x for x in artifacts if x["role"] == "script"]
    explanations = [x for x in artifacts if x["role"] == "explanation"]
    if len(scripts) != 1 or scripts[0]["path"] != script or len(explanations) != 1:
        raise EvidenceError("Record must bind exactly one script and one explanation")
    expected_explanation = str(PurePosixPath(name).parent / "explanation.md")
    if explanations[0]["path"] != expected_explanation:
        raise EvidenceError("Explanation must belong to this record directory")
    return record


def check(root, name, script):
    record = load_record(root, name, script)
    states = []
    unknowns = list(record["unknowns"])
    if record.get("run_context") is None:
        unknowns.append("No run context supplied; execution is unverified.")
    if not any(x["role"] in EVIDENCE_ROLES for x in record["artifacts"]):
        unknowns.append("No supporting evidence declared; numerical and sample claims are unverified.")
    for item in record["artifacts"]:
        try:
            now = snapshot(root, item["path"], item["role"])
            if item["sha256"] is None:
                state = "UNRECORDED" if now["sha256"] is not None else "MISSING"
            elif now["sha256"] is None:
                state = "MISSING"
            else:
                state = "UNCHANGED" if (now["sha256"], now["bytes"]) == (item["sha256"], item["bytes"]) else "CHANGED"
        except (EvidenceError, OSError) as error:
            state = "UNAVAILABLE"
            states.append({"path": item["path"], "role": item["role"], "state": state, "detail": str(error)})
            continue
        states.append({"path": item["path"], "role": item["role"], "state": state})
    changed = any(x["state"] == "CHANGED" for x in states)
    incomplete = bool(unknowns) or any(x["state"] not in ("UNCHANGED", "CHANGED") for x in states)
    return {"status": "STALE" if changed else "INCOMPLETE" if incomplete else "UNCHANGED",
            "record": name, "script": script, "captured_at": record["captured_at"],
            "run_context": record.get("run_context"), "coverage": COVERAGE,
            "incomplete": incomplete, "unknowns": unknowns, "artifacts": states}


def capture(root, script, explanation, evidence, unknowns, run_context):
    script = relative(script)
    source = snapshot(root, script, "script")
    if source["sha256"] is None:
        raise EvidenceError("Required script is missing: " + script)
    explanation = relative(explanation)
    if not safe_path(root, explanation).is_file():
        raise EvidenceError("Required explanation is missing or not a regular file")
    prose = file_bytes(root, explanation)
    if not prose.strip():
        raise EvidenceError("Explanation must not be empty")
    artifacts = [source]
    seen = {script, explanation}
    for value in evidence:
        role, sep, path = value.partition("=")
        if not sep or role not in EVIDENCE_ROLES:
            raise EvidenceError("Evidence must be ROLE=PATH; roles: " + ", ".join(sorted(EVIDENCE_ROLES)))
        relative(path)
        if path in seen:
            raise EvidenceError("Duplicate evidence/script/explanation path: " + path)
        seen.add(path)
        artifacts.append(snapshot(root, path, role))
    for value in unknowns:
        nonempty(value, "unknown")
    if run_context is not None:
        nonempty(run_context, "run_context")
    stamp = datetime.now(timezone.utc)
    slug = re.sub(r"[^a-zA-Z0-9._-]", "-", PurePosixPath(script).name)[:48]
    identity = hashlib.sha256(script.encode("utf-8")).hexdigest()[:16]
    group = REPORTS + "/" + slug + "-" + identity
    version = stamp.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex
    directory = group + "/" + version
    destination = report_path(root, directory)
    # Each capture gets a new directory. Never replace a prior version or source.
    safe_path(root, group).mkdir(parents=True, exist_ok=True)
    destination.mkdir(exist_ok=False)
    written = []
    try:
        output = destination / "explanation.md"
        with output.open("xb") as stream:
            written.append(output)
            stream.write(prose)
        artifacts.append({"role": "explanation", "path": directory + "/explanation.md",
                          "sha256": hashlib.sha256(prose).hexdigest(), "bytes": len(prose)})
        record = {"schema_version": 1, "script": script, "captured_at": stamp.isoformat(),
                  "run_context": run_context, "unknowns": list(unknowns), "artifacts": artifacts}
        output = destination / "evidence.json"
        with output.open("x", encoding="utf-8") as stream:
            written.append(output)
            json.dump(record, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except BaseException:
        for path in reversed(written):
            path.unlink()
        destination.rmdir()
        raise
    return check(root, directory + "/evidence.json", script)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="project root; all other paths are relative to it")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("capture", help="save a new explanation and evidence version")
    make.add_argument("--script", required=True)
    make.add_argument("--explanation", required=True, help="existing Markdown draft to preserve in the record")
    make.add_argument("--evidence", action="append", default=[], metavar="ROLE=PATH")
    make.add_argument("--unknown", action="append", default=[], help="unresolved evidence gap; repeat as needed")
    make.add_argument("--run-context", help="recorded run identifier or explicit static-inspection context; not verified by this tool")
    inspect = commands.add_parser("check", help="check only files declared by an existing record")
    inspect.add_argument("record")
    inspect.add_argument("--script", required=True, help="expected project-relative script identity")
    for command in (make, inspect):
        command.add_argument("--json", action="store_true", help="emit structured findings")
    args = parser.parse_args(argv)
    try:
        root = project_root(args.root)
        if args.command == "capture":
            result = capture(root, args.script, args.explanation, args.evidence, args.unknown, args.run_context)
        else:
            result = check(root, args.record, args.script)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(result["status"] + ": " + result["record"])
            print(result["coverage"])
            for item in result["artifacts"]:
                print(item["state"] + " " + item["role"] + ": " + item["path"])
            for gap in result["unknowns"]:
                print("UNKNOWN: " + gap)
        return 0  # Completed advisory check, including stale/incomplete evidence.
    except (EvidenceError, OSError, ValueError) as error:
        print("explainer_status: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
