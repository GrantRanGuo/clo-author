# Project settings

This file is the editable source for project facts. The host entrypoints project these fields for compatibility; after changing them, run `python3 scripts/sync_adapters.py --write`.

**Project:** [YOUR PROJECT NAME]
**Institution:** [YOUR INSTITUTION]
**Field:** [YOUR FIELD — Economics by default. Can be adapted to Finance, Accounting, Marketing, etc.]
**Branch:** main

Output organization: by-script

`by-script` groups results by producing script; `by-purpose` groups them by analytical purpose. The choice applies inside exploration output folders and is preserved on promotion.

## Research profile and local configuration

Edit `framework/references/domain-profile.md` for research conventions and `framework/references/personal-style-guide.md` for calibrated writing preferences. These are project customization inputs, not replaceable upstream defaults. Existing `.claude/references/` paths are generated compatibility views; conflicting edits there are preserved and reported by the renderer.

Machine-local settings and state remain in their existing locations during Step 1. Do not copy them into this file or distributable defaults.

## Beamer custom environments

| Environment | Effect | Use case |
|---|---|---|
| `[your-env]` | [Description] | [When to use] |

## Current research state

| Component | File | Status |
|---|---|---|
| Paper | `manuscript/main.tex` | [draft/submitted/R&R] |
| Data and analysis | `scripts/` | [not started/in progress/complete] |
| Replication | `manuscript/replication/` | [not started/ready] |
| Job market talk | `manuscript/talks/job_market_talk.tex` | [not started/ready] |

These are template placeholders. Inspect actual files and Git history for current package-development progress; do not treat these rows as evidence that a paper or analysis exists.
