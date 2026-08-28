#!/usr/bin/env bash
# ==============================================================================
# new_research_project.sh — scaffold a new research project from clo-author
# ==============================================================================
#
# Creates <dest>/<project-name>, copies the clo-author framework into it (per
# scripts/scaffold_manifest.txt), generates fresh per-project files, stamps the
# project with the clo-author commit it came from, and initialises git.
#
# Usage:
#   scripts/new_research_project.sh "<Project Name>" [options]
#
# Options:
#   --dest DIR        Parent directory for the new project.
#                     Default: $CLO_PROJECTS_DIR, else the parent of this repo
#                     (i.e. a sibling folder of clo-author).
#   --field TEXT      Value for **Field:** in CLAUDE.md (default: left as placeholder)
#   --institution TEXT
#                     Value for **Institution:** in CLAUDE.md
#   --no-git          Do not `git init` / make the initial commit
#   --github[=VIS]    Also create a GitHub repo and push (VIS = private|public,
#                     default private). Requires `gh` to be authenticated.
#   --force           Allow scaffolding into an existing NON-EMPTY directory
#                     (existing files with the same name are overwritten)
#   --dry-run         Show what would be copied/created; change nothing
#   -h, --help        Show this help
#
# Examples:
#   scripts/new_research_project.sh "Bank Runs and Deposit Insurance"
#   scripts/new_research_project.sh "CEO Pay" --field Finance --github
#   scripts/new_research_project.sh "Pilot" --dest ~/Scratch --no-git --dry-run
# ==============================================================================
set -euo pipefail

# ------------------------------------------------------------------ helpers ---
say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m ✓ \033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m ! \033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m ✗ \033[0m %s\n' "$*" >&2; exit 1; }
usage(){ awk 'NR>4 && /^# =+$/ {exit} NR>4 {sub(/^# ?/,""); print}' "$0"; }

# ------------------------------------------------------------- locate self ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
MANIFEST="$SCRIPT_DIR/scaffold_manifest.txt"
[[ -f "$MANIFEST" ]] || die "manifest not found: $MANIFEST"
[[ -d "$REPO_ROOT/.claude" ]] || die "$REPO_ROOT does not look like a clo-author checkout (.claude/ missing)"

# ------------------------------------------------------------- parse args ---
NAME=""; DEST=""; FIELD=""; INSTITUTION=""
DO_GIT=1; GITHUB=""; FORCE=0; DRY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)      usage; exit 0 ;;
    --dest)         DEST="${2:?--dest needs a value}"; shift 2 ;;
    --dest=*)       DEST="${1#*=}"; shift ;;
    --field)        FIELD="${2:?}"; shift 2 ;;
    --field=*)      FIELD="${1#*=}"; shift ;;
    --institution)  INSTITUTION="${2:?}"; shift 2 ;;
    --institution=*) INSTITUTION="${1#*=}"; shift ;;
    --no-git)       DO_GIT=0; shift ;;
    --github)       GITHUB="private"; shift ;;
    --github=*)     GITHUB="${1#*=}"; shift ;;
    --force)        FORCE=1; shift ;;
    --dry-run)      DRY=1; shift ;;
    --)             shift; break ;;
    -*)             die "unknown option: $1 (see --help)" ;;
    *)              [[ -z "$NAME" ]] && NAME="$1" || die "unexpected argument: $1"; shift ;;
  esac
done
[[ -n "$NAME" ]] || { usage; echo; die "project name is required"; }
[[ "$NAME" != */* ]] || die "project name must not contain '/': $NAME"
if [[ -n "$GITHUB" && "$GITHUB" != private && "$GITHUB" != public ]]; then
  die "--github must be 'private' or 'public' (got: $GITHUB)"
fi

DEST="${DEST:-${CLO_PROJECTS_DIR:-$(dirname "$REPO_ROOT")}}"
DEST="${DEST/#\~/$HOME}"
TARGET="$DEST/$NAME"

# ------------------------------------------------------- pre-flight checks ---
[[ -d "$DEST" ]] || die "destination parent does not exist: $DEST"
if [[ -e "$TARGET" ]]; then
  if [[ -d "$TARGET" && -z "$(ls -A "$TARGET")" ]]; then
    : # empty dir is fine
  elif [[ $FORCE -eq 1 ]]; then
    warn "target exists and is non-empty; --force given, files with same names will be overwritten"
  else
    die "target already exists and is not empty: $TARGET  (use --force to overlay)"
  fi
fi
command -v rsync >/dev/null || die "rsync is required"

SRC_COMMIT="$(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
SRC_DATE="$(git -C "$REPO_ROOT" log -1 --format=%cs 2>/dev/null || echo unknown)"
SRC_REMOTE="$(git -C "$REPO_ROOT" remote get-url origin 2>/dev/null || echo unknown)"
if [[ -n "$(git -C "$REPO_ROOT" status --porcelain 2>/dev/null)" ]]; then
  warn "clo-author working tree has uncommitted changes; the copy reflects the working tree, not commit $SRC_COMMIT"
fi
TODAY="$(date +%Y-%m-%d)"

# ---------------------------------------------------------- build file list ---
FILELIST="$(mktemp)"; trap 'rm -f "$FILELIST"' EXIT
MISSING=0; EXCLUDES=()
while IFS= read -r p; do
  if [[ "$p" == !* ]]; then EXCLUDES+=(--exclude="${p#!}"); continue; fi   # '!path' = exclude
  if [[ -e "$REPO_ROOT/$p" ]]; then printf '%s\n' "$p" >> "$FILELIST"
  else warn "manifest entry not found in repo, skipping: $p"; MISSING=1; fi
done < <(grep -Ev '^[[:space:]]*(#|$)' "$MANIFEST" | sed -E 's/[[:space:]]+#.*$//; s/[[:space:]]*$//')
[[ -s "$FILELIST" ]] || die "nothing to copy — manifest resolved to zero existing paths"

RSYNC_OPTS=(-a -r --files-from="$FILELIST" "${EXCLUDES[@]}"
  --exclude='.DS_Store' --exclude='__pycache__' --exclude='*.pyc' --exclude='.quarto'
  --exclude='.claude/settings.local.json'
  --include='.claude/state/*.example' --exclude='.claude/state/*')

say "Scaffolding new research project"
printf '   name:        %s\n   location:    %s\n   from:        %s @ %s (%s)\n   git init:    %s\n   github:      %s\n' \
  "$NAME" "$TARGET" "$REPO_ROOT" "$SRC_COMMIT" "$SRC_DATE" \
  "$([[ $DO_GIT -eq 1 ]] && echo yes || echo no)" "${GITHUB:-no}"

if [[ $DRY -eq 1 ]]; then
  say "[dry-run] files that would be copied:"
  rsync "${RSYNC_OPTS[@]}" --dry-run --out-format='   %n' "$REPO_ROOT/" "$TARGET/" | sed '/\/$/d'
  say "[dry-run] would also generate: README.md MEMORY.md SESSION_REPORT.md .clo-author.json"
  exit 0
fi

# ------------------------------------------------------------------- copy ---
mkdir -p "$TARGET"
rsync "${RSYNC_OPTS[@]}" "$REPO_ROOT/" "$TARGET/"
ok "framework copied ($(find "$TARGET" -type f -not -path '*/.git/*' | wc -l | tr -d ' ') files)"

# ------------------------------------------------- per-project fresh files ---
cd "$TARGET"

# CLAUDE.md placeholders
if [[ -f CLAUDE.md ]]; then
  python3 - "$NAME" "$FIELD" "$INSTITUTION" <<'PY'
import sys, re, pathlib
name, field, inst = sys.argv[1:4]
p = pathlib.Path("CLAUDE.md"); s = p.read_text()
s = s.replace("[YOUR PROJECT NAME]", name)
s = s.replace("[YOUR-PROJECT]/", name + "/")
if field: s = re.sub(r"\*\*Field:\*\* \[.*?\]", f"**Field:** {field}", s)
if inst:  s = s.replace("[YOUR INSTITUTION]", inst)
p.write_text(s)
PY
  ok "CLAUDE.md: project name filled in${FIELD:+, field=$FIELD}${INSTITUTION:+, institution=$INSTITUTION}"
fi

cat > README.md <<MD
# $NAME

Research project scaffolded from [clo-author](${SRC_REMOTE}) (commit \`$SRC_COMMIT\`, $SRC_DATE).

## Getting started

Open this folder in Claude Code and say:

> I am starting a research project on [TOPIC]. Read CLAUDE.md and help me set up.

Then fill in the remaining \`[BRACKETED PLACEHOLDERS]\` in \`CLAUDE.md\` and
\`.claude/references/domain-profile.md\` (or run \`/discover interview\`).

## Layout

See the *Folder Structure* section of \`CLAUDE.md\`.

## Upgrading the framework

\`/tools upgrade\` refreshes \`.claude/\` from clo-author without touching paper,
data, scripts, or bibliography. The source commit is recorded in \`.clo-author.json\`.
MD

cat > MEMORY.md <<MD
# Project Memory — $NAME

Corrections and learned facts that persist across sessions.
When a mistake is corrected, append a \`[LEARN:category]\` entry below.

---

<!-- Append new entries below. Most recent at bottom. -->
MD

cat > SESSION_REPORT.md <<MD
# Session Report — $NAME

## $TODAY — Project scaffolded

**Operations:**
- Created from clo-author \`$SRC_COMMIT\` ($SRC_DATE) via \`new_research_project.sh\`

**Decisions:**
- —

**Results:**
- Framework in place; placeholders in \`CLAUDE.md\` and \`.claude/references/domain-profile.md\` still to fill
MD

cat > .clo-author.json <<JSON
{
  "scaffolded_from": "$SRC_REMOTE",
  "clo_author_commit": "$SRC_COMMIT",
  "clo_author_commit_date": "$SRC_DATE",
  "scaffolded_on": "$TODAY",
  "project_name": "$NAME"
}
JSON
ok "generated README.md, MEMORY.md, SESSION_REPORT.md, .clo-author.json"

# hooks must stay executable
chmod +x .claude/hooks/* 2>/dev/null || true

# data mirror: copy this machine's config (gitignored) and symlink data/mirror
MIRROR_CFG="$REPO_ROOT/.claude/state/data-mirror.json"
if [[ -f "$MIRROR_CFG" ]]; then
  mkdir -p .claude/state
  cp "$MIRROR_CFG" .claude/state/data-mirror.json
  MROOT=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("root",""))' "$MIRROR_CFG")
  if [[ -n "$MROOT" && -d "$MROOT" ]]; then
    ln -sfn "$MROOT" data/mirror
    ok "data mirror linked: data/mirror -> $MROOT (read-only, see data-sourcing.md)"
  else
    warn "data-mirror.json copied but root '$MROOT' not found; create the data/mirror symlink manually"
  fi
fi

# ------------------------------------------------------------------- git ---
if [[ $DO_GIT -eq 1 ]]; then
  if [[ -d .git ]]; then
    warn "existing .git found; skipping git init"
  else
    git init -q -b main
    git add -A
    git commit -q -m "Scaffold from clo-author $SRC_COMMIT

Created with scripts/new_research_project.sh on $TODAY."
    ok "git initialised on branch main with initial commit"
  fi
  if [[ -n "$GITHUB" ]]; then
    command -v gh >/dev/null || die "--github requested but gh is not installed"
    SLUG="$(printf '%s' "$NAME" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g')"
    if gh repo create "$SLUG" "--$GITHUB" --source . --remote origin --push >/dev/null; then
      ok "GitHub repo created ($GITHUB): $(git remote get-url origin)"
    else
      warn "gh repo create failed; local repo is intact, create the remote manually"
    fi
  fi
fi

# --------------------------------------------------------------- summary ---
say "Done."
cat <<TXT

   cd "$TARGET"
   claude          # then: "I am starting a research project on [TOPIC]. Read CLAUDE.md and help me set up."

Next: fill in CLAUDE.md placeholders and .claude/references/domain-profile.md
      (or run /discover interview inside the new project).
TXT
[[ $MISSING -eq 0 ]] || warn "some manifest entries were missing — review scripts/scaffold_manifest.txt"
