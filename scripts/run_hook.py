#!/usr/bin/env python3
"""Native hook entrypoint; the script location anchors the project after relocation."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from framework.runtime.context import HookResult, context_from_event, decode_hook_json
from framework.runtime import guard, lifecycle, lint


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', choices=('claude', 'codex'), required=True)
    parser.add_argument('--handler', choices=('guard', 'lifecycle', 'lint'), required=True)
    args = parser.parse_args(argv)
    event = {}
    ctx = None
    try:
        raw = sys.stdin.buffer.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('Hook input exceeds 1 MiB')
        event = decode_hook_json(raw)
        ctx = context_from_event(event, args.host, ROOT)
        evaluate = {'guard': guard.evaluate, 'lifecycle': lifecycle.evaluate, 'lint': lint.evaluate}[args.handler]
        result = evaluate(event, ctx)
    except (ValueError, OSError, RuntimeError, TypeError) as exc:
        prefix = 'Hook validation failed: ' if args.handler == 'guard' else 'Hook advisory: '
        result = HookResult('error', 'validation_failed', prefix + str(exc)[:400])
    except Exception:
        # An unexpected handler fault must still use the native guard/advisory contract.
        prefix = 'Hook validation failed: ' if args.handler == 'guard' else 'Hook advisory: '
        result = HookResult('error', 'handler_error', prefix + 'unexpected handler error.')
    # Even a damaged or unavailable diagnostics installation must preserve the native decision.
    try:
        from framework.runtime.receipts import record
        record(ROOT, args.host, ctx.session_id if ctx else None, event, args.handler, result)
    except Exception:
        pass
    message = result.message
    if not message:
        return 0
    if args.handler == 'guard':
        # Exit 2 + stderr is the supported denial contract on both hosts.
        print(message[:2000], file=sys.stderr)
        return 2
    if args.handler == 'lint':
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': message}}))
    else:
        print(message[:2500])
    return 0


if __name__ == '__main__':
    sys.exit(main())
