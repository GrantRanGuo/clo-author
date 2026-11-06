#!/bin/bash
# Manual linter compatibility entrypoint.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
exec bash "$ROOT/framework/runtime/lint-scripts.sh" "$@"
