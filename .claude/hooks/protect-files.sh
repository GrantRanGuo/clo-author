#!/bin/bash
# Compatibility wrapper; shared logic lives in framework/runtime.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
exec python3 "$ROOT/scripts/run_hook.py" --host claude --handler guard
