---
name: scaffold
description: Create a new research project folder from this clo-author template. Copies the framework (.claude/, CLAUDE.md, manuscript/ skeleton, templates, scripts, data dirs) into a new sibling folder, fills in the project name, stamps the source commit, and initialises git. Use when the user says "start a new research project", "scaffold a project", "create a project folder for [topic]", or "/scaffold [name]".
argument-hint: "\"<Project Name>\" [--field X] [--institution Y] [--dest DIR] [--github[=private|public]] [--no-git] [--dry-run]"
allowed-tools: Read,Bash,AskUserQuestion
user-invocable: true
---

# Scaffold -- New Research Project from clo-author

Creates a fresh research-project folder from this repository. This skill lives only in clo-author (it is excluded from copies via `scripts/scaffold_manifest.txt`); the projects it creates carry the full framework but not this skill.

**Input:** `$ARGUMENTS` -- a project name (quote it if it has spaces) plus optional flags. All flags pass straight through to `scripts/new_research_project.sh`.

---

## Workflow

### Step 1: Resolve the name and options

- If no name was given, ask for one with `AskUserQuestion` (also ask field, e.g. Finance / Economics, since it is cheap to fill in now).
- Default destination is the parent of this repo (`../<Project Name>`), i.e. a sibling folder in the user's Projects directory. Only pass `--dest` if the user named a different location.
- Do **not** add `--github` unless the user asked for a GitHub repo. Do **not** add `--force` unless the user explicitly wants to overlay an existing folder.

### Step 2: Dry-run first if anything is unusual

If the target might already exist, or the user gave a non-default `--dest`, run with `--dry-run` and show the summary before the real run.

### Step 3: Run the scaffolder

```bash
scripts/new_research_project.sh "<Project Name>" [flags]
```

The script:
1. Copies every path listed in `scripts/scaffold_manifest.txt` (rsync; excludes `.DS_Store`, `settings.local.json`, `.claude/state/*`, and `!`-negated manifest entries)
2. Fills `[YOUR PROJECT NAME]` (and `--field` / `--institution` if given) into `CLAUDE.md`
3. Generates fresh `README.md`, `MEMORY.md`, `SESSION_REPORT.md`
4. Writes `.clo-author.json` recording the clo-author commit the project came from (used by `/tools upgrade`)
5. `git init -b main` + initial commit (skip with `--no-git`); optional `gh repo create` with `--github`

### Step 4: Report

Relay the script's summary verbatim: the new path, file count, and the "next steps" block. Remind the user to open the new folder in Claude Code and run `/discover interview` or fill in `CLAUDE.md` + `.claude/references/domain-profile.md`.

---

## What gets copied vs. what stays here

| Copied into new project | Stays in clo-author only |
|---|---|
| `.claude/` (agents, skills, rules, hooks, references, settings.json) | `.claude/skills/scaffold/` |
| `CLAUDE.md` (placeholders filled where known) | `README.md`, `CHANGELOG.md`, `MEMORY.md`, `SESSION_REPORT.md` (fresh ones generated) |
| `manuscript/` skeleton, `Bibliography_base.bib`, `data/`, `scripts/R/`, `scripts/generate_*.py`, `scripts/promote.py` | `guide/`, `docs/` (framework website) |
| `templates/`, `explorations/`, `reference/` (papers, slides, ledger; own-work ships empty) | `quality_reports/demo/`, `plans/*`, `session_logs/*` (clo-author dev history) |
| `.gitignore`, `.github/workflows/compile-paper.yml` | `scripts/new_research_project.sh`, `scripts/scaffold_manifest.txt` |

To change the list, edit `scripts/scaffold_manifest.txt` -- never hard-code paths in the script.

---

## Related

- `/tools upgrade` -- the reverse direction: refresh `.claude/` in an existing project from the latest clo-author.
- `/new-project` -- runs *inside* a scaffolded project to drive the research pipeline. `/scaffold` creates the folder; `/new-project` fills it.
