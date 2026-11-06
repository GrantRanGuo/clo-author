#!/usr/bin/env bash
# The Python implementation validates and stages the complete new project.
set -euo pipefail
CLO_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$CLO_SCRIPT_DIR/framework_package.py" "$@"
