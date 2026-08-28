#!/bin/bash
# Block accidental edits to protected files
# Customize PROTECTED_PATTERNS below for your project
INPUT=$(cat)
TOOL=$(echo "$INPUT" | jq -r '.tool_name')
FILE=""

# Extract file path based on tool type
if [ "$TOOL" = "Edit" ] || [ "$TOOL" = "Write" ]; then
  FILE=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')
fi

# No file path = not a file operation, allow
if [ -z "$FILE" ]; then
  exit 0
fi

# ============================================================
# CUSTOMIZE: Add patterns for files you want to protect
# Uses basename matching — add full paths for more precision
# ============================================================
PROTECTED_PATTERNS=(
  "settings.json"
  "strategy-memo-*.md"
  "referee-report-*.md"
  "quality-score-*.json"
)

# ------------------------------------------------------------
# Promotion gate (see .claude/rules/explorations.md):
# manuscript/tables/ and manuscript/figures/ are written ONLY by
# scripts/promote.py; the ledger is edited only by that script.
# ------------------------------------------------------------
case "$FILE" in
  */manuscript/tables/*|*/manuscript/figures/*|manuscript/tables/*|manuscript/figures/*)
    echo "Promotion gate: $FILE is under manuscript/tables|figures. Write the artifact to explorations/<slug>/output/ and ask the PI to /promote it (INV-18/INV-24)." >&2
    exit 2 ;;
  */data/mirror/*|data/mirror/*)
    echo "Data mirror is READ-ONLY: $FILE. Request additions from the mirror agent; never edit the mirror (data-sourcing.md)." >&2
    exit 2 ;;
  */data/raw/*|data/raw/*)
    echo "data/raw/ is append-only: files arrive once and are never edited in place. Fix problems in the cleaning script and write to data/cleaned/ (data-sourcing.md)." >&2
    exit 2 ;;
  */manuscript/PROMOTIONS.md|manuscript/PROMOTIONS.md)
    echo "Promotion gate: PROMOTIONS.md is maintained by scripts/promote.py (via /promote). Do not edit it directly." >&2
    exit 2 ;;
esac

BASENAME=$(basename "$FILE")
for PATTERN in "${PROTECTED_PATTERNS[@]}"; do
  if [[ "$BASENAME" == "$PATTERN" ]]; then
    echo "Protected file: $BASENAME. Edit manually or remove protection in .claude/hooks/protect-files.sh" >&2
    exit 2
  fi
done

exit 0
