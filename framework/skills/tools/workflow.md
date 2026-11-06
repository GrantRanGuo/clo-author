# Tools

Utility subcommands for project maintenance and infrastructure.

**Input:** `$ARGUMENTS` — subcommand followed by any arguments.

---

## Subcommands

### `/tools dashboard [--open]` — Project Dashboard
Regenerate the project dashboard HTML file.

```bash
python3 scripts/generate_dashboard.py
```

When opening the result, use the exact path printed by the command. It may be a separate preview beside an existing dashboard. The CLI inventories project-local files and skips the data mirror and symbolic links.

### `/tools commit [message]` — Git Commit
The explicit commit request authorizes committing the relevant changes. PR creation, push, and merge require their own applicable authorization.
- Run git status to identify changes
- Stage relevant files (never stage .env or credentials)
- Create commit with descriptive message
- Apply task-appropriate checks and any required research review under `framework/rules/quality.md`; do not fabricate a project score for maintenance

### `/tools compile [file]` — LaTeX Compilation
Automated multi-pass compilation via latexmk.

For papers:
```bash
cd manuscript && latexmk [file]
```

For talks:
```bash
cd manuscript/talks && latexmk [file]
```

Note: `manuscript/latexmkrc` configures XeLaTeX, TEXINPUTS, and BIBINPUTS. Falls back to manual 3-pass if latexmk is unavailable.

### `/tools validate-bib` — Bibliography Validation
Cross-reference all \cite{} keys in paper and talk files against Bibliography_base.bib.
Report: missing entries, unused entries, duplicate keys.
Then check `reference/VERIFICATION.md` (see `reference.md`): cited keys with no ledger row, CORE rows whose `reference/papers/<bibkey>.pdf` is missing, `% UNVERIFIED` keys cited in the manuscript.

### `/tools lint [file|dir]` — Mechanical Code Linting
Run grep-based checks on R/Python/Julia scripts against the coding standards' prohibited patterns. Catches mechanical violations before the coder-critic's judgment review.

```bash
bash .claude/hooks/lint-scripts.sh [target]
```

- **Single file:** `/tools lint scripts/02_estimate.R`
- **Directory:** `/tools lint scripts/` (recursive)
- **Default:** `/tools lint` (lints `scripts/`)

**What it checks (drawn from `framework/references/coding-standards-*.md`):**

| Check | R | Python | Julia | Severity |
|-------|---|--------|-------|----------|
| Absolute paths | x | x | x | HIGH |
| `setwd()` / `os.chdir()` / `cd()` | x | x | x | HIGH |
| Missing seed (stochastic code) | x | x | x | HIGH |
| `install.packages()` / `pip install` | x | x | | HIGH |
| `rm(list = ls())` | x | | | MEDIUM |
| `T`/`F` literals | x | | | MEDIUM |
| `sapply()` | x | | | MEDIUM |
| `attach()`/`detach()` | x | | | MEDIUM |
| `<<-` global assignment | x | | | MEDIUM |
| `stargazer` / `plyr` | x | | | MEDIUM |
| `set.seed()` position (after line 30) | x | | | MEDIUM |
| Wildcard imports | | x | | MEDIUM |
| `np.random.seed()` global state | | x | | MEDIUM |
| Bare `except:` | | x | | MEDIUM |
| `eval`/`@eval` runtime | | | x | MEDIUM |
| Late `library()`/`import`/`using` | x | x | x | LOW |
| `print()` for status | x | | | LOW |
| `require()` | x | | | LOW |
| `1:n` patterns | x | | | LOW |

**Output:** Findings by file with severity, line number, and fix suggestion. Always advisory (exit 0).

**When to use:**
- Before `/review --code` — catches mechanical violations instantly
- Before commits — quick sanity check
- The coder-critic focuses on judgment (strategy alignment, numerical plausibility, design); this catches the grep-able stuff

### `/tools journal` — Research Journal
Regenerate the research journal timeline from quality reports and git history.
Shows chronological record of agent actions, phase transitions, scores, decisions.

### `/tools context` — Context Status
Show current context status and session health.
Use host-visible context information if available; do not invent a token percentage. Identify the active plan and recoverable state.

### `/tools deploy` — Deploy Guide Site
Render Quarto guide site and publish to GitHub Pages.
```bash
cd guide && quarto publish gh-pages --no-browser
```

### `/tools learn` — Extract Learnings
Draft evidence-backed reusable guidance from the current session. Follow `framework/rules/meta-governance.md`; write durable memory or change shared policy only when that action is authorized.

### `/tools install` and `/tools upgrade` — Apply a local package release

Use the selected local release's `scripts/apply_clo_author.py`. Resolve the source checkout and destination from the request; ask only for a consequential missing destination/source. Read `framework/distribution/INSTALLATION.md` for the relevant mode, supported resolutions, and recovery. No download or publication is needed.

1. Run `plan --source SOURCE --project PROJECT`. The tool detects creation, first-time adoption, supported legacy migration, or a versioned update; `--mode` can assert intent. A preview alone does not write the project.
2. Add `--stage NEW_EXTERNAL_DIRECTORY` to prepare exact files and diffs. Review actual conflicts and record `plan_sha256`. Use scoped resolutions in a new plan; retain local research and project conventions. Legacy entrypoint guidance requires an explicit retain-or-merge choice.
3. Within an authorized installation/update, apply with `apply --plan STAGE/plan.json --expect-sha256 REVIEWED_PLAN_HASH` and retain the backup ID. Do not ask for approval again for the same authorized scope. A plan-only request remains read-only; changed inputs need a fresh reviewed plan.
4. Use `status --project PROJECT` and adapter checks to report installed files, configuration, and unresolved dependencies. Native trust and execution require actual host evidence. `rollback --project PROJECT --backup BACKUP_ID` restores recorded bytes/modes while preserving later edits by refusing conflicts.

Existing native settings receive only the staged additive hook changes on first installation; `--hooks preserve` also preserves absence and disabled states. Later upgrades retain native configuration. Unknown ancestry is never guessed; shared-source projects missing a baseline can supply an exact old distribution. `scripts/upgrade_project.py` remains compatible for verified-baseline updates. Local regeneration remains `python3 scripts/sync_adapters.py --write`.

---

## Bundled Resources (Level 3)

| Resource | Path | When |
|----------|------|------|
| Gotchas | `gotchas.md` | Relevant subcommand pitfalls |

---

## Principles
- **Each subcommand is lightweight.** No multi-agent orchestration needed.
- **Compile uses latexmk.** Handles multi-pass and biber automatically.
- **validate-bib catches drift.** Run before commits to catch broken citations.
- **Upgrade preserves content.** Infrastructure changes, your paper doesn't.
