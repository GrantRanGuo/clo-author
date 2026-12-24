#!/usr/bin/env python3
"""Show project hook declarations and recent shared-runner evidence for each host."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    import framework_package as package
    from framework.runtime import receipts
    from framework.runtime.context import decode_hook_json
except ImportError:
    if __name__ != "__main__":
        raise
    print("Hook status dependencies are unavailable. Run hook_status.py from a complete installation "
          "with --root pointing to this project.", file=sys.stderr)
    sys.exit(2)

MAX_SESSIONS = 8


def config_document(raw):
    value = decode_hook_json(raw)
    if not isinstance(value, dict):
        raise ValueError("Project hook configuration must be an object")
    if "disableAllHooks" in value and type(value["disableAllHooks"]) is not bool:
        raise ValueError("Invalid project disable flag")
    package.validate_hook_shape(value)
    return value


def declaration(event, layers, default):
    """Compare structured entries and exact commands without executing or splitting shell text."""
    template = default["hooks"][event][0]
    expected = template["hooks"][0]
    group_metadata = {k: v for k, v in template.items() if k != "hooks"}
    exact = disabled = count = 0
    for layer in layers:
        for group in layer.get("hooks", {}).get(event, []):
            for hook in group["hooks"]:
                count += 1
                if hook.get("command") != expected["command"] or hook.get("type") != "command":
                    continue
                if any(d.get("enabled") is False or d.get("disabled") is True for d in (group, hook)):
                    disabled += 1
                elif hook == expected and {k: v for k, v in group.items() if k != "hooks"} == group_metadata:
                    exact += 1
    if any(layer.get("disableAllHooks") is True for layer in layers):
        return "disabled_in_project_file"
    if exact:
        return "matches_package"
    if disabled:
        return "disabled_declaration"
    return "custom_or_other" if count else "absent"


def configuration(root, host):
    empty = dict.fromkeys(receipts.EVENTS, "unknown")
    try:
        fingerprint, raw = receipts.project_configs(root, host)
    except FileNotFoundError:
        return None, "missing", dict.fromkeys(receipts.EVENTS, "absent"), None
    except (OSError, ValueError):
        return None, "unreadable", empty, None
    try:
        layers = [config_document(value) for value in raw.values()]
    except (ValueError, package.PackageError, RecursionError):
        return None, "invalid", empty, None
    try:
        with receipts.directory(root, ["framework", "distribution"]) as folder:
            default = config_document(receipts.bounded_read(folder, host + "-defaults.json", receipts.MAX_CONFIG))
        rows = {event: declaration(event, layers, default) for event in receipts.EVENTS}
    except (OSError, ValueError, package.PackageError, KeyError, IndexError, RecursionError):
        return fingerprint, "reference_unavailable", empty, None
    group = default["hooks"]["PreToolUse"][0]
    matcher = group.get("matcher", "")
    eligible = None
    if rows["PreToolUse"] == "matches_package" and set(group) <= {"hooks", "matcher"}:
        if matcher in ("", "*"):
            eligible = receipts.FILE_TOOLS
        elif isinstance(matcher, str) and set(matcher.split("|")) <= receipts.TOOLS:
            eligible = receipts.FILE_TOOLS.intersection(matcher.split("|"))
    return fingerprint, "read", rows, eligible


def runtime_check(root):
    """Check readable paths only. Never import the selected project's runner."""
    names = package.HOOK_RUNNER_FILES | package.HOOK_RECEIPT_FILES
    issues = {}
    for name in sorted(names):
        try:
            path = package.safe(root, name)
            if not path.is_file():
                issues[name] = "missing_or_nonregular"
            elif not os.access(path, os.R_OK):
                issues[name] = "unreadable"
        except (OSError, package.PackageError):
            issues[name] = "unsafe_or_unreadable"
    return {"checked_files": len(names), "issues": issues,
            "runner_files": "incomplete" if issues.keys() & package.HOOK_RUNNER_FILES else "present",
            "receipt_files": "incomplete" if issues.keys() & package.HOOK_RECEIPT_FILES else "present"}


def session_report(session, rows, eligible):
    rows = sorted(rows, key=lambda row: row["time_ns"])
    events = {}
    unmatched = Counter()
    for event, handler in receipts.EVENTS.items():
        observations = [r for r in rows if r["event"] == event and r["handler"] == handler]
        last = observations[-1] if observations else None
        events[event] = {
            "outcomes": dict(Counter(r["outcome"] for r in observations)),
            "last": {k: last[k] for k in ("time_ns", "outcome", "reason")} if last else None,
            "exposure": "runner_entry_observed" if observations else "unknown",
        }
    for row in rows:
        if receipts.EVENTS.get(row["event"]) != row["handler"]:
            unmatched[row["outcome"]] += 1

    # Correlate actual matching tool completions and earlier guard entries within
    # this session/window. A successful pre-hook alone cannot establish completion.
    pairs = None
    if eligible is not None:
        preceding = set()
        pairs = {"paired": 0, "without_prior_guard_receipt": 0, "without_call_id": 0}
        for row in rows:
            key = (row["tool"], row["call"])
            if row["tool"] not in receipts.TOOLS:
                continue
            if row["handler"] == "guard" and row["event"] == "PreToolUse" and row["call"]:
                preceding.add(key)
            if row["handler"] == "lint" and row["event"] == "PostToolUse" and row["tool"] in eligible:
                if not row["call"]:
                    pairs["without_call_id"] += 1
                elif key in preceding:
                    pairs["paired"] += 1
                else:
                    pairs["without_prior_guard_receipt"] += 1
        if sum(pairs.values()) and not events["PreToolUse"]["last"]:
            events["PreToolUse"]["exposure"] = "matching_tool_completion_observed"
    if not events["PostToolUse"]["last"] and any(r["event"] == "PreToolUse" and r["handler"] == "guard"
            and r["tool"] in receipts.FILE_TOOLS and r["reason"] == "allowed" for r in rows):
        events["PostToolUse"]["exposure"] = "pre_tool_seen_completion_unknown"
    return {"session_sha256": session, "events": events, "file_tool_completions": pairs,
            "unclassified_outcomes": dict(unmatched)}


def inspect(root, host, hours, session=None, now=None):
    config, config_state, declarations, eligible = configuration(root, host)
    rows, store_state, invalid, rotated = receipts.read_store(root, host)
    now = time.time_ns() if now is None else now
    start = now - hours * 3600 * 10**9
    selected = receipts.digest(session) if session is not None else None
    project = receipts.digest(str(root))
    exclusions, unattributed = Counter(), Counter()
    sessions = defaultdict(list)
    for row in rows:
        if row["project"] != project:
            exclusions["different_project"] += 1
        elif selected is not None and row["session"] is not None and selected != row["session"]:
            exclusions["other_session"] += 1
        elif not start <= row["time_ns"] <= now:
            exclusions["outside_window"] += 1
        elif row["config"] is None or config is None:
            exclusions["unknown_config"] += 1
        elif row["config"] != config:
            exclusions["different_config"] += 1
        elif row["session"] is None:
            unattributed[row["outcome"]] += 1
        else:
            sessions[row["session"]].append(row)
    if selected:
        sessions.setdefault(selected, [])
    ordered = sorted(sessions, key=lambda s: max((r["time_ns"] for r in sessions[s]), default=0), reverse=True)
    return {"host": host, "project_config": config_state, "config_sha256": config,
            "declarations": declarations, "store": store_state, "invalid_rows": invalid,
            "previous_segment_present": rotated, "window_hours": hours, "excluded": dict(exclusions),
            "unattributed_outcomes": dict(unattributed), "omitted_sessions": max(0, len(ordered) - MAX_SESSIONS),
            "sessions": [session_report(s, sessions[s], eligible) for s in ordered[:MAX_SESSIONS]]}


def display(report):
    print("Project hook declarations and retained runner evidence ({}h).".format(report["window_hours"]))
    print("Host trust and effective settings require host inspection.")
    runtime = report["runtime"]
    print("Shared runtime: {} paths checked, runner files={}, receipt files={}, issues={}".format(
        runtime["checked_files"], runtime["runner_files"], runtime["receipt_files"], runtime["issues"]))
    for h in report["hosts"]:
        print("\n{}  project config={}  receipt store={}".format(h["host"], h["project_config"], h["store"]))
        for event, status in h["declarations"].items():
            print("  {}  {}".format(event, status))
        if not h["sessions"]:
            print("  No attributable session receipts in scope. Eligible event exposure is unknown.")
        for session in h["sessions"]:
            print("  Session " + session["session_sha256"][:12])
            for event, data in session["events"].items():
                last = data["last"]
                if last:
                    stamp = datetime.fromtimestamp(last["time_ns"] / 10**9, timezone.utc).isoformat(timespec="seconds")
                    print("    {}  {}  latest={} ({})  {}".format(event, data["outcomes"], last["outcome"], last["reason"], stamp))
                else:
                    print("    {}  no matching receipt  exposure={}".format(event, data["exposure"]))
            pairs = session["file_tool_completions"]
            if pairs and sum(pairs.values()):
                print("    Completed file-tool receipts: " + json.dumps(pairs, sort_keys=True))
            if session["unclassified_outcomes"]:
                print("    Other event/handler combinations: " + str(session["unclassified_outcomes"]))
        if h["omitted_sessions"]:
            print("  Additional sessions omitted: " + str(h["omitted_sessions"]))
        if h["excluded"] or h["unattributed_outcomes"] or h["invalid_rows"]:
            print("  Excluded: {}  Without session: {}  Invalid rows: {}".format(
                h["excluded"], h["unattributed_outcomes"], h["invalid_rows"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT), help="project to inspect (defaults to this installation)")
    parser.add_argument("--host", choices=sorted(receipts.HOST_CONFIG), help="default: both")
    parser.add_argument("--session", help="actual session ID supplied by the selected host")
    parser.add_argument("--hours", type=int, default=24, help="receipt window, 1–168 hours (default 24)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.hours <= 168:
        parser.error("--hours must be between 1 and 168")
    if args.session is not None and (not args.host or not args.session.strip() or len(args.session) > 256
            or any(ord(c) < 32 or ord(c) == 127 for c in args.session)):
        parser.error("--session requires --host and a valid hook-provided session ID")
    try:
        root = package.root_path(args.root)
        if not all(package.safe(root, p).is_file() for p in ("PROJECT.md", "framework/manifest.json")):
            parser.error("--root must be a clo-author project")
        checked = [args.host] if args.host else list(receipts.HOST_CONFIG)
        report = {"schema_version": 1, "window_hours": args.hours, "evidence": "local shared-runner invocations",
                  "host_trust": "unverified", "runtime": runtime_check(root), "hosts": [inspect(root, h, args.hours, args.session) for h in checked]}
    except (OSError, ValueError, package.PackageError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        display(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
