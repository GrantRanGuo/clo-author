# Clo-Author

[Fork version 26.12.3 · December 25, 2026](CHANGELOG.md)

A research scaffold for **Claude Code and Codex**: literature search, data preparation, estimation, writing, independent review, and submission preparation. Both hosts use the same editable research guidance in `framework/` and project facts in `PROJECT.md`.

The package contains 22 research roles and 18 skills; new research projects receive 17 skills because `scaffold` belongs to the template. Claude uses `/name`; Codex uses `$name` or a request for the named skill. Codex roles use the `clo-` prefix and inherit the active model and reasoning settings.

Current documentation source: [`guide/`](guide/). The [published upstream guide](https://hugosantanna.github.io/clo-author/) may describe an earlier release.

**Using Codex in an existing project?** [Copy a prompt for GitHub releases](#codex-prompts-for-github-releases) to add missing folders, preview a first installation or assess an upgrade.

## Start a research project

Check the [installation prerequisites](framework/distribution/INSTALLATION.md#installation-prerequisites) for the local runtime and the client version required by your chosen model. For an update, also [review preserved project guidance and promotion records](framework/distribution/INSTALLATION.md#check-an-existing-project).

Keep this repository as the template. From its root:

```bash
bash scripts/new_research_project.sh "Bank Runs and Deposit Insurance" --field Finance
```

This creates a new sibling folder with both host adapters and the research skeleton. The default performs **no git initialization, commit, or publication**. If the folder already exists, use [the installer](#apply-the-package-to-a-project). If clo-author is installed but `data/`, `explorations/` or `reference/` is missing, [preview only the missing folders](#complete-an-installed-project).

```bash
# Preview without creating the destination
bash scripts/new_research_project.sh "Bank Runs and Deposit Insurance" --field Finance --dry-run

# Choose the parent directory
bash scripts/new_research_project.sh "Bank Runs and Deposit Insurance" --dest "/path/to/Research Projects"

# Explicitly initialize git and make the initial commit
bash scripts/new_research_project.sh "Bank Runs and Deposit Insurance" --git

# Explicitly create and publish a GitHub repository
bash scripts/new_research_project.sh "Bank Runs and Deposit Insurance" --github=private
```

Other options: `--institution TEXT`, `--no-git`, and `--github=public`. See `bash scripts/new_research_project.sh --help` for the complete interface. There is no force-overlay option. The scaffold skill is `/scaffold` in Claude and `$scaffold` in Codex.

Open the new folder in either host and request:

> Read PROJECT.md. Help me set up a research project on [TOPIC], using the existing project conventions.

Fill in `PROJECT.md` and `framework/references/domain-profile.md`, or use the discover skill's interview mode. Regenerate the native views after source edits:

```bash
python3 scripts/sync_adapters.py --check
python3 scripts/sync_adapters.py --write
```

Follow the [native operation checks](framework/distribution/INSTALLATION.md#check-native-operation) before relying on protection. Codex reviews folder trust and hook trust separately. Use `/hooks` for hook review. On either host, compare native events with `python3 scripts/hook_status.py` for the current session. See [hook setup and coverage](framework/runtime/README.md).

## What to edit

| Editable input | Purpose |
|---|---|
| `PROJECT.md` | Project name, institution, field, output organization, and project state |
| `framework/CONTRACT.md` and `framework/rules/` | Shared authorization, evidence, workflow, and quality guidance |
| `framework/references/` | Domain, journal, voice, and language conventions |
| `framework/skills/`, `framework/agents/`, `framework/manifest.json` | Shared workflows, role contracts, and native metadata |
| Native hook/settings files and local configuration | Host-specific execution controls; maintained separately from adapter generation |

`CLAUDE.md`, `AGENTS.md`, `.claude/{skills,agents,rules,references}/`, `.agents/skills/`, and `.codex/agents/` are generated views. The renderer reports customized outputs as conflicts instead of overwriting them. Preserve and reconcile customizations into the shared sources. [Source map and ownership](framework/README.md).

Claude loads applicable path-scoped rules. Codex loads the relevant canonical rules through `AGENTS.md`'s task-routing table. Neither host should read every rule or duplicate an already loaded exported body. Model names in examples do not override your configured model.

## Research workflows

| Skill | Purpose |
|---|---|
| `new-project` | Coordinate the research pipeline from an idea |
| `discover` | Research interview, literature search, data discovery, ideation |
| `strategize` | Identification strategy, pre-analysis plan, formal theory |
| `analyze` | Inspect data, implement specified cleaning, or run reviewed analysis |
| `promote` | Execute the PI-authorized promotion of a specific result; verify or list the ledger |
| `write` | Draft sections, revise prose, or extract a supported voice guide |
| `review` | Comprehensive audit, triage, remediation check, or simulated peer review |
| `explain` | Explain a selected research script with sample/measurement evidence and bounded freshness checks |
| `coherence` | Advisory LaTeX links, numerical candidates, and English prose counts |
| `revise` | Classify referee comments and implement authorized revisions |
| `talk` | Create, audit, and compile Quarto RevealJS or Beamer talks |
| `submit` | Journal targeting, replication packaging, audit, and final readiness |
| `dashboard` | Generate an overview or a separate preview while preserving existing dashboards |
| `tools` | Overleaf draft sync with PI approval, compile, validate citations, lint, commit, and maintenance |
| `checkpoint` | Save local project handoff records; memory/vault writes need separate authorization |
| `freeze` / `careful` | Restrict writes to named directories / add destructive-command checks |
| `scaffold` | Create a new project from the template |

Languages follow the task: **Python preparation, Stata estimation, Python or supplemental R figures**, and Julia on request. Discover the actual Stata runner before execution; a missing tool is reported at that step. A do-file alone is not a completed estimate. See [language policy](framework/rules/language-policy.md).

An ordinary in-scope request authorizes the work it asks for. An approved plan does not require new approval at every phase. Consequential missing research choices, explicit pauses, changed scope, and protected actions still control dependent work. An assessment-only request authorizes investigation and reporting; it does not authorize production repairs.

Run `python3 scripts/generate_dashboard.py` for a self-contained dashboard. Open the printed path. When an existing page differs, the CLI creates a sibling preview. The quality-gate detail command uses the same preservation and status rules. Both report missing evidence as unknown. The data inventory skips the mirror and symbolic links.

Working drafts can use [Overleaf sync](framework/overleaf.md) through `$tools overleaf` (Codex) or `/tools overleaf` (Claude). Pull coauthor edits into a review folder, prepare an exact outgoing diff, and obtain **explicit PI permission for every push**. Uploads are never automatic; research data and internal project files are outside the selected manuscript mapping.

Manuscript paths live in project-owned [`project-layout.json`](framework/project-layout.md). The shared tools use this configuration for sync, promotion, protection, compilation and manuscript inspection. Ordinary upgrades preserve it; `python3 scripts/project_layout.py show` displays the effective paths. Projects without the file retain the historical defaults.

For advisory LaTeX checks, use `/coherence` in Claude or `$coherence` in Codex. Direct commands and coverage limits are in the [canonical workflow](framework/skills/coherence/workflow.md). These checks never edit manuscript sources or determine readiness.

## Independent review and readiness

Research producers have paired critics; critics investigate and may recompute in temporary locations while preserving production sources. Creators do not give themselves independent scores. Comprehensive audits finish all independent applicable checks even after a fatal finding. Three unsuccessful rounds trigger diagnosis, not an automatic request to repeat an approval.

| Readiness stage | Requirement |
|---|---|
| Substantial research artifact or reviewed commit candidate | Applicable reviews at least 80; required checks complete; no blocking finding |
| Reviewed PR candidate | Applicable reviews at least 90 and relevant verification passed |
| Full research submission | Weighted overall at least 95; every applicable scored component at least 80; all required reviews and verification passed |

Required missing or stale evidence stays **pending**. A failed component blocks readiness regardless of the aggregate; only justified non-applicability permits exclusion. A score grants no permission to commit, push, publish, or promote. Small maintenance changes receive task-appropriate checks without a manufactured research score. [Canonical quality policy](framework/rules/quality.md).

**Current submission checks.** Preserve earlier scorecards. For a new submission assessment, link the [version 2 scorecard](templates/quality-report.md) to the [verifier's ten-check report](framework/skills/submit/templates/verification-report.md) by path, reviewed revision and SHA-256. A historical pass alone leaves current submission readiness pending. Commit and PR checks retain their existing scope.

## Results and promotion

All computed tables, figures, and objects go to `explorations/<slug>/output/`. Existing raw inputs and configured data mirrors remain immutable. Research files and source registrations make the analysis reproducible.

New Stata estimation do-files follow the [Stata standard](framework/references/coding-standards-stata.md). They save a native fit and the actual estimation sample keys for each successful model, then map reported columns to their run IDs. To check a refactor, request [`$tools stata-reproduce CONFIG --run DIR`](framework/skills/tools/references/stata-reproduce.md) in Codex or `/tools stata-reproduce CONFIG --run DIR` in Claude Code. The comparison uses separate copies and requires Stata MCP.

For substantive estimation, [record each attempt](framework/skills/analyze/references/specification-history.md), including null results, failed fits and retries. Reconcile the record with the plan and an independent execution log. For a headline number repeated in a paper or talk, use the [claim-source map](framework/skills/write/templates/claim-source-map.md) to check each appearance against the original value at its own units and precision.

After the PI explicitly authorizes a particular result:

```bash
python3 scripts/promote.py add explorations/main-analysis/output/tables/reg_main.tex --as tables/reg_main.tex --script scripts/stata/04_estimation.do --reason "PI authorized this headline result"
python3 scripts/promote.py verify --strict
python3 scripts/promote.py list
```

Promotion copies the result and records its source and SHA-256 in `manuscript/PROMOTIONS.md`. Producers otherwise present a promotion request. Direct writes into manuscript result folders or manual ledger edits are prohibited. Trusted hooks check supported operations; native sandbox and filesystem controls cover the limits described in [the runtime contract](framework/runtime/README.md).

For a Stata result, the [promotion reminder](framework/rules/explorations.md#stata-reminder-at-promotion) prompts you to preserve the original do-file, clean up a separate replication copy and request [B1](framework/skills/tools/references/stata-reproduce.md) to verify unchanged results. Promotion leaves the code untouched. The paired comparison runs only on request.

## Project layout

This example shows a project in use. The first authorized promotion creates the promotion ledger when it is absent. The installer leaves research results and exploration work to their respective workflows.

```text
your-project/
├── PROJECT.md                   # Editable project facts
├── framework/                   # Shared sources, profiles, and runtime
├── CLAUDE.md                    # Generated Claude entrypoint
├── AGENTS.md                    # Generated Codex entrypoint
├── .claude/                     # Claude native views, hooks, and settings
├── .agents/skills/              # Codex skills
├── .codex/                      # Prefixed Codex roles and native hooks
├── manuscript/                  # Paper, talks, promoted results, replication
│   └── PROMOTIONS.md            # Result provenance ledger
├── explorations/<slug>/output/  # Computed research results
├── data/                        # Registered raw inputs, cleaned data, docs
├── scripts/                     # Python, Stata, and optional R/Julia code
├── reference/                   # Source PDFs and verification records
├── coauthor_meetings/           # Progress reports (reports/) and meeting minutes (minutes/)
├── quality_reports/             # Reviews, plans, and research handoffs
└── templates/                   # Reusable manuscript and report resources
```

The scaffold records schema-3 provenance in `.clo-author.json` and portable content-addressed assets under `.clo-author/baseline/`. Provenance distinguishes baseline and installed file hashes and modes, records actual source content and Git commit when available, and reports whether the source checkout was dirty (unknown without Git). Existing schema-2 projects remain upgradable. A commit hash alone does not describe uncommitted template changes. Local sessions, credentials, mirror connections, and machine-specific settings are excluded from new-project copying. The manifest in [`scripts/scaffold_manifest.txt`](scripts/scaffold_manifest.txt) maps each research-skeleton destination to its clean source under [`scaffold/`](scaffold/README.md); it never falls back to working research files when a template is missing.

The [distribution inventory](framework/distribution.json) lists individual package files and maps editable project defaults to curated templates. Creation and update previews report excluded extras under `framework/` and `templates/`. Tests use disposable projects. Project-specific migration records stay in the local development checkout.

New manuscripts default to [Journal of Finance prose](framework/rules/content-standards.md#journal-of-finance-prose). Explicit guidance, an author's own style and the existing manuscript take precedence. Choose the target journal and formatting separately. Use [`--style-profile FILE`](framework/distribution/INSTALLATION.md#writing-profile-for-a-new-project) to import a reviewed Markdown guide into one new project. Existing projects retain their local profiles.

## Apply the package to a project

In Claude Code request `/tools install`. In Codex request `$tools install`. Name the complete local release and your project. For a preview, ask to see the proposed changes before anything is applied. Both hosts use the same installer.

| Starting point | What to expect |
|---|---|
| Missing or empty folder | A full new project |
| First installation in a populated folder | The framework and safe missing research paths together. Choose `--framework-only` to omit the research additions. |
| Already installed | Ordinary upgrades leave missing research paths alone. Use `--scaffold-only` to add them separately. |
| Older Claude project | Review migration conflicts first. Check for missing research paths after migration. |

Start with the complete release outside the project. The following commands inspect the destination and preview the detected operation.

```bash
RELEASE="/path/to/clo-author"
PROJECT="/path/to/Research Project"
python3 "$RELEASE/scripts/apply_clo_author.py" status --project "$PROJECT"
python3 "$RELEASE/scripts/apply_clo_author.py" plan --source "$RELEASE" --project "$PROJECT"
```

### Complete an installed project

If `status` reports `installed: true` and missing research paths, the following read-only preview selects just the three common groups. Use a complete release at least as new as the installed framework. Check that `plan --help` includes `--scaffold-only`. The original 26.12 installer predates this option. The destination can stay on 26.12.

```bash
python3 "$RELEASE/scripts/apply_clo_author.py" plan --source "$RELEASE" --project "$PROJECT" \
  --scaffold-only --scaffold-groups data,explorations,reference
```

Omit `--scaffold-groups` to consider all seven groups. Check `research_scaffold` for proposed additions, held paths and warnings. Zero framework changes can accompany new directories and files. Existing content stays in place, including empty ledgers. A new source ledger contains no historical registrations.

Follow [preview and apply](framework/distribution/INSTALLATION.md#preview-and-apply) to stage the **same options**, review the diffs, apply the recorded digest and keep the backup ID. First adoption preserves surrounding instruction text and leaves paper CI opt-in. See the [installation reference](framework/distribution/INSTALLATION.md) for layout, native trust, legacy conflicts and recovery.

## Upgrade an existing project

Use a reviewed local source checkout. Planning without `--stage` is read-only:

```bash
python3 /path/to/clo-author/scripts/upgrade_project.py plan --source /path/to/clo-author --project "/path/to/Research Project"
```

Stage an inspectable plan in a new directory outside both the source and destination project:

```bash
python3 /path/to/clo-author/scripts/upgrade_project.py plan --source /path/to/clo-author --project "/path/to/Research Project" --stage /tmp/clo-upgrade-review
```

Review `plan.json` and the per-file base/local/incoming views. Unchanged managed files can advance; local/custom files are preserved; true conflicts require a resolution. Rerun `plan` with a new stage directory and the relevant per-file options:

| Plan option | Resolution |
|---|---|
| `--keep-local PATH` | Keep this project file |
| `--take-upstream PATH` | Explicitly select the incoming managed file |
| `--resolve PATH=FILE` | Supply the reviewed merged contents from `FILE` |

Existing `PROJECT.md`, profiles, and native hook/settings configurations remain preserved even with these options. A customized generated view must be reconciled into its canonical source or explicitly replaced with `--take-upstream` for that exact native path. Changed incoming hook definitions are reported as `configuration-review-required`; existing configuration is retained for a separate native review.

Unknown baselines fail closed. Shared-source projects without supported provenance can supply an exact supported old distribution using `--baseline PATH`. For a supported pre-shared-source layout, use `apply_clo_author.py plan --mode migrate` and resolve its reported overlaps. Migration records the accepted incoming baseline without inventing old ownership. Corrupt claimed metadata requires repair; it never silently becomes adoption.

Record the plan SHA-256 printed during review. Apply requires that reviewed digest; do not recalculate it from a changed plan to bypass a mismatch.

```bash
python3 /path/to/clo-author/scripts/upgrade_project.py apply --plan /tmp/clo-upgrade-review/plan.json --expect-sha256 REVIEWED_PLAN_HASH
python3 /path/to/clo-author/scripts/upgrade_project.py rollback --project "/path/to/Research Project" --backup BACKUP_ID
```

Apply validates the reviewed inputs, backs up changes, and records recovery information. Rollback restores the backed-up state while guarding against later edits. Project facts, domain/style/journal customizations, native settings, research files, and local state are preserved; inspect conflict and preservation reports before applying. Do not delete and replace an entire host directory.

Keep `.clo-author.json` and `.clo-author/baseline/` with the project in version control and when moving it. Backups under `.clo-author/upgrades/<BACKUP_ID>/` and the lock at `.clo-author/upgrades/upgrade.lock` are local recovery state. The tool's lock coordinates its writers; it cannot make arbitrary external edits race-free. Adapter regeneration updates local views; it does not fetch an upstream release or substitute for a reviewed upgrade.

Codex’s native importer can create extra unprefixed roles alongside the package’s `clo-*` roles. If duplicates appear, preserve their contents and inspect the native import history before resolving drift. Automatic import preferences are user-owned. [Adapter ownership](framework/README.md)

## Codex prompts for GitHub releases

Open the **research project folder** in Codex and paste one complete prompt. Codex can fetch a full [GitHub release](https://github.com/GrantRanGuo/clo-author/releases) and run its installer from a temporary directory outside your project.

| Goal | What the prompt authorizes |
|---|---|
| [Add missing research folders](#add-missing-research-folders) | Create missing paths in three groups after checking the plan. Keep the installed framework version. |
| [Preview a first installation](#preview-a-first-installation) | Show the framework and research folders that would be added to an existing project. Wait for review. |
| [Preview a framework upgrade](#preview-a-framework-upgrade) | Assess the update and report missing research folders separately. Wait for review. |

### Add missing research folders

```text
Add missing data, explorations and reference folders to the current
research project without upgrading its installed framework.

Download or clone the latest stable GitHub Release (26.12.3 or later)
from https://github.com/GrantRanGuo/clo-author into a temporary directory
outside the project. Use a release at least as new as the installation.
Report the selected tag. Use that release's scripts/apply_clo_author.py
for every step.

Check status and verify the installed baseline. Preview the plan with
--scaffold-only --scaffold-groups data,explorations,reference

Show proposed additions, preserved paths and warnings. Stop for review
if the baseline is invalid, the layout is ambiguous, coverage is partial
or blocked, or there are conflicts or framework changes. If all requested
paths exist, report that and stop. Do not switch to adoption or upgrade.

If the plan only adds missing paths in these three groups, stage it with
the same flags in a private directory outside both folders. Review the
diff and apply the unchanged plan using its recorded SHA-256. Preserve
existing research, settings, permissions, model choices and framework files.

Verify the installed version and baseline are unchanged. Repeat the preview
to confirm zero additions. Report what was created, the release used and
the backup ID for rollback. Do not commit or push.
```

### Preview a first installation

```text
Preview a first installation of clo-author in this existing research
project. Leave the project unchanged.

Download or clone the latest stable GitHub Release (26.12.3 or later)
from https://github.com/GrantRanGuo/clo-author into a temporary directory
outside the project. Report the selected tag. Use that release's
scripts/apply_clo_author.py to check status.

If the detected mode is adopt, run a read-only plan with --mode adopt
and include all eligible research folders and starter files. If another
mode is detected, explain why and stop.

Show proposed additions, conflicts and project-specific risks. Explain
how existing research, instructions, customizations, permissions and
model settings will be preserved. Stop for my review. Do not stage,
apply, commit or push.
```

### Preview a framework upgrade

```text
Assess upgrading the current research project's clo-author installation.
Leave the project unchanged.

Download or clone the latest stable GitHub Release (26.12.3 or later)
from https://github.com/GrantRanGuo/clo-author into a temporary directory
outside the project. Use that release's scripts/apply_clo_author.py to
check status. Report the installed version, source commit if available,
baseline integrity and proposed release tag.

For a verified installation, run a read-only plan with --mode upgrade.
If the baseline cannot be verified, explain the issue and stop.

Summarize changes to skills, rules, agents and hooks. Flag conflicts,
compatibility risks and effects on local customizations, permissions and
model settings. Explain how to preserve research files and how to back up,
verify and roll back the update.

If research folders are missing, show a separate read-only plan using
--scaffold-only. Stop for my review. Do not stage, apply, commit or push.
```

## Requirements and verification

Python 3.9+ and a POSIX filesystem are required for scaffold, upgrade, and hook utilities. Python 3.9 is an upstream end-of-life compatibility floor; use a maintained Python release for new environments. Use Claude Code or Codex with the native capabilities needed for your task. LaTeX/latexmk, Stata and its runner, R, Julia, and Quarto are needed only for the corresponding research or rendering work. Git is needed for explicit git setup; `gh` and an authenticated account are needed for explicit GitHub publication.

During the September migration, representative native hook calls were observed with Codex CLI 0.153.4 and Claude Code 2.1.263. Separate checks exercised Codex role selection and model inheritance, and a later Stata MCP check exported a synthetic table. Each observation applies to the host and operation tested. [Runtime coverage](framework/runtime/README.md)

Run the adapter check and the framework suite from a release checkout to verify both host exports, project installation and disposable fixtures locally. [Framework test instructions](tests/README.md)

This scaffold supports research judgment; scores do not measure publishability and simulated referees do not replace expert review.

## Origin

Forked from [hugosantanna/clo-author](https://github.com/hugosantanna/clo-author), created by [Hugo Sant'Anna](https://hsantanna.org) at UAB. This fork is maintained by Grant Ran Guo as a personal research template. Review and integrate upstream changes in the template before using the project upgrader.

MIT License.
