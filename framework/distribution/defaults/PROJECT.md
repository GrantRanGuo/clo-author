# Project settings

Edit project facts here. After changing them, run `python3 scripts/sync_adapters.py --write` to update the host instructions.

**Project:** [YOUR PROJECT NAME]
**Institution:** [YOUR INSTITUTION]
**Field:** [YOUR FIELD — Economics by default. Can be adapted to Finance, Accounting, Marketing, etc.]
**Branch:** main

Output organization: by-script

`by-script` groups results by producing script. `by-purpose` groups them by analytical purpose. The choice applies inside exploration output folders and is preserved on promotion.

## Research profile and local configuration

New manuscript prose defaults to Journal of Finance style where the author, project, venue and existing text leave the choice open. See `framework/rules/content-standards.md`. Choose the target journal and submission format separately.

Keep field conventions in `framework/references/domain-profile.md`, journal preferences in `framework/references/journal-profiles.md` and writing preferences in `framework/references/personal-style-guide.md`. These files belong to this project. Regenerate the Claude copies with the same command after editing. If you imported a shared voice, the local copy is independent of the original.

Keep machine-local settings and private state out of this file and the release templates.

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

Replace the placeholders with verified project details. Check `project-layout.json` for the configured paths.
