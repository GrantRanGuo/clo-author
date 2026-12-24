# Tools

Utility subcommands for project maintenance and infrastructure.

**Input:** `$ARGUMENTS` — subcommand followed by any arguments.

---

## Permission refusals

If the user declines an action or the host denies permission, stop that action and any steps that depend on it. Do not retry it, delegate it or use another route. Do not suggest changing permissions or completing the action manually, including running commands or pasting edits.

Preserve completed work and continue independent authorized steps. Report verified results and what remains pending. Identify the denied action and target without inferring broader restrictions. If saving is denied, return the full requested draft in chat when permitted and label it unsaved.

## Subcommands

### `/tools dashboard [--open]` — Project Dashboard
Regenerate the project dashboard HTML file.

```bash
python3 scripts/generate_dashboard.py
```

When opening the result, use the exact path printed by the command. It may be a separate preview beside an existing dashboard. The CLI inventories project-local files and skips the data mirror and symbolic links.

### `/tools commit [message]` — Git Commit
The explicit commit request authorizes committing the relevant changes. PR creation, push, and merge require their own applicable authorization.
- Inspect `git status` and the diff. Preserve unrelated changes and exclude credentials, `.env` and local state.
- Stage only the requested changes and inspect the staged diff. Run applicable checks and independent reviews under `framework/rules/quality.md` against that candidate. Recheck affected work after edits.
- Report blockers. Once applicable checks pass, commit only the authorized changes and verify the result.

### `/tools compile [file]` — LaTeX Compilation
Automated multi-pass compilation via latexmk.

For papers:
```bash
python3 scripts/project_layout.py compile
# For an explicitly selected source: add --file NAME.tex
```

For talks:
```bash
python3 scripts/project_layout.py compile --talks --file NAME.tex
```

Paths come from project-owned `project-layout.json` (historical `manuscript/` defaults when absent). Run `python3 scripts/project_layout.py show` to inspect them. Respect the project’s engine, bibliography backend and search paths in `latexmkrc`. If latexmk is unavailable, report the missing tool before choosing a project-appropriate manual compilation.

### `/tools overleaf [template|status|pull|prepare|push]` — Working-draft sync

Read `framework/overleaf.md` and use `scripts/overleaf_sync.py`. Configure an exact manuscript file mapping; prepare locally and pull into separate review snapshots as needed. Present the destination, plan ID, full diff and any binary changes before asking for push permission. **Every push requires a fresh explicit PI instruction for that exact plan.** Record its actual wording and conversation reference; never manufacture approval arguments. Setup, a generic sync request, a passing review, and earlier pushes do not supply it. If approval is already explicit for the prepared, unchanged plan, execute that single attempt without asking again. Any stale/expired/consumed plan or retry requires a new preview and fresh PI approval. No automatic or alternate upload route is allowed. Preserve promotion controls when integrating incoming changes.

### `/tools validate-bib` — Bibliography Validation
Check all citation keys in the paper and talks against the configured bibliography (`python3 scripts/project_layout.py show`). Include the actual project commands, such as `\citep` or `\textcite`, and Quarto `@key` citations where applicable.
Report: missing entries, unused entries, duplicate keys.
Then check `reference/VERIFICATION.md` (see `reference.md`): cited keys with no ledger row, CORE rows whose `reference/papers/<bibkey>.pdf` is missing, `% UNVERIFIED` keys cited in the manuscript.

### `/tools lint [file|dir]` — Mechanical Code Linting
Run the shared manual linter from the project root. It checks selected absolute paths in Python, Stata, R and Julia files. The extra language checks below apply to Python, R and Julia. For Stata, inspect the do-file and execution log separately under `framework/rules/language-policy.md`.

```bash
bash framework/runtime/lint-scripts.sh scripts/
```

- For one file, use `/tools lint scripts/python/01_clean.py` or `/tools lint scripts/stata/02_estimate.do`.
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
Build a chronological timeline of agent actions, phase transitions and decisions from quality reports and Git history. Follow `framework/rules/logging.md` for journal entries.

Keep each event's score status consistent in the saved timeline, any unsaved draft and the chat summary.

- Use “score unreported” when the source is silent and a status is needed.
- Use “no score issued” only when the source explicitly says so. Preserve narrower statements such as “no numerical score issued”.
- Copy reported scores and their scales exactly, including zero. Report pending decisions separately.

Check each summary claim against every event it covers. A gate can explicitly report no score while the pilot's score remains unreported.

### `/tools context` — Context Status
Show current context status and session health.
Use host-visible context information if available; do not invent a token percentage. Identify the active plan and recoverable state.

### `/tools deploy` — Deploy Guide Site
Available in the template repository with a configured `guide/` site. Ordinary project scaffolds omit it. Verify the site and destination first. Publication to GitHub Pages requires explicit authorization for that deployment. A local render request only authorizes a local build.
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
- Use the configured build and validate the bibliography before commits affecting citations.
- **Upgrade preserves content.** Infrastructure changes, your paper doesn't.
