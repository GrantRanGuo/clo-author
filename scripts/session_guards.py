#!/usr/bin/env python3
"""Set safeguards for one actual host session; no project-wide/default guard state."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # A binding preview should leave a clean project untouched.

from framework.runtime.context import context_from_event
from framework.runtime.lifecycle import MAX_ENTRY_BYTES, bind_checkpoint, bound_document
from framework.runtime.state import DEFAULT_TTL, load_state, update_state


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, choices=("claude", "codex"))
    parser.add_argument("--session", required=True, help="Exact session ID supplied by the hook context; do not substitute a child thread ID")
    parser.add_argument("--root", type=Path, default=ROOT)
    subcommands = parser.add_subparsers(dest="command", required=True)
    freeze = subcommands.add_parser("freeze", help="Allow writes only inside named directories, or disable with off")
    freeze.add_argument("paths", nargs="+")
    careful = subcommands.add_parser("careful", help="Enable or disable destructive-command checks")
    careful.add_argument("mode", choices=("on", "off"))
    subcommands.add_parser("status")
    for name in ("bind-plan", "bind-checkpoint"):
        bind = subcommands.add_parser(name)
        bind.add_argument("path", help="Existing project Markdown document, or off")
        bind.add_argument("--dry-run", action="store_true", help="Preview without creating or changing session state")
        if name == "bind-checkpoint":
            bind.add_argument("--entry-stdin", action="store_true",
                              help="Match one exact saved UTF-8 entry from stdin, including line endings (up to 1 MiB)")
    args = parser.parse_args(argv)
    try:
        ctx = context_from_event({"cwd": os.getcwd(), "session_id": args.session}, args.host, args.root)
        if not ctx.session_id:
            raise ValueError("An actual session ID is required; pass --session from the hook context")
        if args.command == "status":
            print(json.dumps(load_state(ctx), indent=2, sort_keys=True))
            return 0
        # Select the entry outside the short state lock. Capture rechecks the saved bytes.
        binding = None
        if args.command == "bind-checkpoint":
            if args.entry_stdin and args.path == "off":
                raise ValueError("Cannot combine --entry-stdin with off")
            if args.path != "off":
                entry = sys.stdin.buffer.read(MAX_ENTRY_BYTES + 1) if args.entry_stdin else None
                binding = bind_checkpoint(ctx, args.path, entry)
        elif args.command == "bind-plan" and args.path != "off":
            binding = str(bound_document(ctx, args.path))
        now = time.time()

        def mutate(state):
            if args.command in ("bind-plan", "bind-checkpoint"):
                key = "bound_plan" if args.command == "bind-plan" else "checkpoint"
                if binding is None:
                    state.pop(key, None)
                else:
                    state[key] = binding
                state.pop("snapshot", None)
                return
            guard = {"active": True, "expires_at": now + DEFAULT_TTL}
            if args.command == "careful":
                guard["active"] = args.mode == "on"
            else:
                guard["active"] = args.paths != ["off"]
                allowed = []
                if guard["active"]:
                    for raw_path in args.paths:
                        path = (ctx.cwd / Path(raw_path).expanduser()).resolve()
                        if not path.is_dir():
                            raise ValueError("Freeze paths must be existing directories: " + raw_path)
                        allowed.append(str(path))
                guard["allowed_paths"] = sorted(set(allowed))
            state.setdefault("guards", {})[args.command] = guard
            state["expires_at"] = now + DEFAULT_TTL

        dry_run = getattr(args, "dry_run", False)
        if dry_run:
            state = load_state(ctx, now=now)
            mutate(state)
        else:
            state = update_state(ctx, mutate, now=now)
        report = {"host": ctx.host, "session_id": ctx.session_id, "guards": state.get("guards", {}),
                  "bound_plan": state.get("bound_plan"), "checkpoint": state.get("checkpoint")}
        if dry_run:
            report["dry_run"] = True
        print(json.dumps(report, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print("clo-author: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
