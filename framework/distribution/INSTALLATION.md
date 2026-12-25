# Install and update local projects

Use the selected local release's `scripts/apply_clo_author.py`. It detects a new project, first-time adoption, a supported older Claude layout, or a versioned update. Both hosts use the same planner and recovery engine. Installation performs no download, Git write, native host invocation, or global configuration change.

**Already installed but missing research folders?** [Preview only the missing paths](#preview-and-apply) with `--scaffold-only`. First adoption in a populated folder includes [safe research additions](#research-groups) by default. Use `--framework-only` to opt out. Routine updates preserve deliberate omissions.

## Installation prerequisites

Use a complete local release with [distribution schema 3](#destination-modes), Python 3.9 or later and a POSIX filesystem. Prefer a maintained Python release. The `new_research_project.sh` wrapper also needs Bash. The local planner works before you sign in to either host. Install research tools such as Stata or LaTeX only for tasks that use them.

Keep the release and project in separate, non-nested folders. The installed copy omits the `scaffold/` template tree. For additions, use a complete release with `--scaffold-only` that is at least as new as the installed framework. The option first appeared in 26.12.1. Use the matching release or a later compatible installer for status and previews. The 26.12.2 installer does not recognize `scripts/stata_reproduce.py` in a 26.12.3 project. The 26.12.1 installer similarly rejects `scripts/spec_history.py` in a 26.12.2 project. Keep the baseline intact and switch to the matching installer. Retain the release used for each operation and its backup ID for rollback. The filesystem must support exclusive hard links between the project's recovery directory and the starter file locations. Keep the project idle during application and recovery.

### Check the client for your chosen model

Run `python3 --version` and, for the host you use, `codex --version` or `claude --version` in the terminal that will start the session. A desktop application can bundle a different client. If a model is missing, check the active executable with `command -v codex` or `command -v claude`, then confirm access in the intended account and workspace.

| Model and sign-in | Documented client minimum | Version tested with this package |
|---|---|---|
| GPT-6.3 Astra with ChatGPT sign-in | [Codex CLI 0.177.1](https://help.openai.com/en/articles/11165333-chatgpt-enterprise-and-edu-models-and-limits) | 0.180.0 |
| Claude Fable 5.2 | [Claude Code 2.1.321](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan) | 2.1.352 and 2.1.353 |

These model-specific examples were checked on 24 December 2026. Follow the linked provider guidance for later changes. The package inherits your host's model and reasoning settings. You can use another supported model. Installing the package leaves clients, subscriptions and model selections unchanged.

## Writing profile for a new project

Omit `--style-profile` to start with [Journal of Finance prose](../rules/content-standards.md#journal-of-finance-prose) and a blank personal guide. Explicit author, project and venue instructions, a populated guide and the manuscript's established voice take precedence. The prose default leaves the field, target journal and submission format open.

To share an existing voice, select a Markdown file you have reviewed for this audience. Check examples, quotations and source paths before sharing. Both creation commands accept this option.

```sh
bash scripts/new_research_project.sh "Example study" --dest /path/to/projects --style-profile "/path/to/Reviewed voice.md" --dry-run
python3 scripts/apply_clo_author.py plan --source . --project "/path/to/projects/Example study" --style-profile "/path/to/Reviewed voice.md" --stage /tmp/example-study-review
```

In the preview, `style_profile.source` identifies the personal guide. `neutral` means the uncalibrated template and `selected` means the file you supplied. The SHA-256 covers that file. `style_profile.prose_fallback` names the shared default for any choices left open.

A staged plan records the local input path and verifies the digest again on apply. Keep the review directory private because it contains the selected content. If the guide changes, prepare a fresh plan. Existing projects retain their profiles during adoption, migration and upgrade. The option is available only for new projects.

The selected guide is copied once into `framework/references/personal-style-guide.md`. Codex reads this project file and Claude uses the generated `.claude/references/personal-style-guide.md`. Both start with owner-only access and may travel with the project through Git or file sharing. The portable baseline holds the neutral release template. Metadata records the installed hash and permissions separately. Subsequent edits to the original guide do not sync to this project.

## Preview and apply

### Identify the destination

Set the two paths in the same shell. `status` reads the project without requiring a `--source` argument. It distinguishes installation ancestry, research path coverage and native configuration. Neither a copied skill nor a missing research folder establishes ancestry.

```sh
RELEASE="/path/to/clo-author"
PROJECT="/path/to/Research Project"
python3 "$RELEASE/scripts/apply_clo_author.py" status --project "$PROJECT"
```

### Choose one read-only preview

For a **first installation** in a populated folder, expect `detected_mode: adopt`. The following preview proposes the framework and eligible research additions together. Append `--framework-only` to install just the framework, or `--scaffold-groups data,explorations,reference` to restrict the research portion.

```sh
python3 "$RELEASE/scripts/apply_clo_author.py" plan --source "$RELEASE" --project "$PROJECT" --mode adopt
```

For an **installed project** with `installed: true` and a verified baseline, use the following preview when the three common groups are missing. This bypasses the framework update. The installed version, native settings, profiles, generated views and baseline stay unchanged.

```sh
python3 "$RELEASE/scripts/apply_clo_author.py" plan --source "$RELEASE" --project "$PROJECT" \
  --scaffold-only --scaffold-groups data,explorations,reference
```

Omit `--scaffold-groups` to consider all seven groups on either route. For other operations, see [destination modes](#destination-modes). A plain `plan` on an installed project previews a framework upgrade. Its unstaged coverage report is advisory.

### Read the result

Until `--stage` is supplied, these commands write neither a stage nor project files. For the additive routes, `changed_files` counts framework changes. Check `research_scaffold.proposed_directories` and `proposed_files` separately. For example, an installed 26.12 project originally containing only a README can show **0 framework changes, 10 directories and 9 files** for the three groups above.

Use `plan --json` with the same arguments for full details. Inspect `research_scaffold.proposed` for exact paths and file hashes, `preserved` for existing paths, `out_of_scope` for unselected groups and `blocked` and `warnings` for issues. Read the coverage status separately from the overall plan status.

| Coverage | Next step |
|---|---|
| `missing` | Review the proposed directories and files. |
| `partial` | Some additions are held. Check the paths and reasons. Proceed only if the safe subset meets the request. |
| `blocked` | No requested addition can proceed. Inspect the local layout, access or writer issue and prepare a fresh preview. |
| `complete` | The selected paths are present. Contents, historical coverage and research readiness still need their own checks. |

For example, `references/` can hold the `reference` group while `data` remains eligible. Keep the local arrangement or select a narrower scope. Never force a duplicate tree. A plan with conflicts or fully blocked additions exits 1. Invalid options or unsafe inputs can produce an error and exit 2.

### Stage the same scope and apply

Repeat the chosen preview **with every scope flag retained** and append `--stage` with a new private directory outside both trees. The example below continues the three-group **installed project** preview. For first adoption, repeat the adoption command instead, including `--framework-only` if selected.

```sh
STAGE="/tmp/clo-install-review"
python3 "$RELEASE/scripts/apply_clo_author.py" plan --source "$RELEASE" --project "$PROJECT" \
  --scaffold-only --scaffold-groups data,explorations,reference --stage "$STAGE"
```

Review `plan.json`, the directory list, per-file `diffs/` and any `comparisons/`. The stage can contain private configuration. Record the printed `plan_sha256` of the reviewed, ready plan. A preview-only request stops before application. For an authorized apply, replace `REVIEWED_PLAN_HASH` with that digest.

```sh
python3 "$RELEASE/scripts/apply_clo_author.py" apply --plan "$STAGE/plan.json" --expect-sha256 REVIEWED_PLAN_HASH
```

If inputs change, review a fresh plan. Never recalculate the hash to bypass a mismatch. Save the returned backup ID, run `status` again and check the selected paths. After adoption the detected mode changes to `upgrade`. Use a read-only `--scaffold-only` preview to verify the requested groups on either installed project. A repeat with no gaps has zero additions and creates no new transaction.

## Research groups

These are the only groups for `--scaffold-groups`. Use a comma-separated list of distinct names. The installer creates missing paths and preserves existing research files, even empty or read-only ones.

| Group | Eligible directories | Starter content |
|---|---|---|
| `data` | `data/{raw,cleaned,docs}` | `data/SOURCES.md` with an empty table for a recognized writer |
| `explorations` | `explorations/ARCHIVE` and its parent | `explorations/README.md` with a neutral index |
| `reference` | `reference/{papers,slides,own-work}` | `reference/VERIFICATION.md` with no verified entries |
| `manuscript` | Configured root, tables, figures and talks. The default layout also includes `sections`, `preambles`, `replication` and `supplementary` | No paper, bibliography, build settings or promotion ledger |
| `scripts` | `scripts/{python,R,stata}` | No analysis code |
| `meetings` | `coauthor_meetings/{reports,minutes}` | `coauthor_meetings/README.md` |
| `reports` | `quality_reports/{plans,session_logs,merges}` | No review or session history |

Only new eligible leaf directories get curated `.gitkeep` files. Raw inputs and manuscript tables and figures receive no placeholders. Git can omit empty directories on a fresh checkout. Keep mirrors, results and historical records separate. The promotion tool creates `PROMOTIONS.md` when needed for an authorized promotion.

The planner checks the importer and its append helper by content without running destination code. It uses the proposed pair on adoption and the local pair for completion. The original 26.11 pair needs seven columns. The December preview and 26.12 pair need eight. A modified or unknown pair holds creation of a missing ledger. Resolve that warning before ingestion. Existing ledgers stay untouched. Review any pre-existing raw data and exploration history separately because the installer never infers earlier registrations or results.

## Destination modes

`project-layout.json` holds project-owned manuscript paths (see `framework/project-layout.md`). Ordinary updates preserve it. For an explicitly authorized setup or path migration, add `--resolve project-layout.json=/absolute/path/to/reviewed.json` to the plan command. The staged configuration is validated and native entrypoints/rule scopes are regenerated in the same transaction; existing research is never moved. This scoped exception does not permit replacing other project configuration during an upgrade.

| Detected operation | Behavior |
|---|---|
| `new` | Missing or empty directory: create both adapters, the research skeleton, and version records. `--name`, `--field`, and `--institution` supply facts. The destination basename is the default name. |
| `adopt` | For an existing folder without package ancestry, install the framework, compose entrypoints and add eligible missing research paths in one transaction. `--framework-only` omits additions. Paper CI remains opt-in. |
| `migrate` | Older Claude layout with `CLAUDE.md`, both workflow/agent rule files, and the `new-project` skill: expose overlaps for explicit resolution. These markers identify a compatible layout, not ownership or an exact historical version. |
| `upgrade` | Compare the verified baseline, current local files and incoming release. No missing research paths are restored. |

`--mode new|adopt|migrate|upgrade` asserts intent and refuses a mismatch. Malformed metadata, unsupported schemas, and missing/corrupt claimed baselines never silently become adoption.

`--scaffold-only` is a separate plan option for a verified installation. It cannot be combined with framework choices such as a baseline, resolutions, hooks, roles, paper CI, profile or project facts. Finish any migration or layout change separately. `--framework-only` applies only to adoption and excludes a group selector. For a project with only loose skills, inspect the detected mode and conflicts before proceeding.

For a new installation or update, use a source with **distribution schema 3** in `framework/distribution.json` and all required runtime files. If an older shared-source project lacks a recorded baseline, supply the complete old distribution with `--baseline /path/to/old-distribution`. The installer accepts distribution schemas 1 and 2 only for this explicit baseline reconstruction. A version string or commit label alone cannot supply the old files.

Historical scaffolder records are also supported for `migrate`: `.clo-author.json` must contain the five string fields `scaffolded_from`, `clo_author_commit`, `clo_author_commit_date`, `scaffolded_on`, and `project_name`, with only an optional string `note`. Values must be nonempty single-line text; the commit must be 7–40 hexadecimal characters and both dates valid `YYYY-MM-DD` dates. There must be no schema/file-ownership claims, shared manifest, generated registry, or nonempty baseline directory, and all four legacy-layout anchors must exist. Empty baseline directories left after rollback do not establish ancestry. Other historical formats still require separate assessment; removing metadata is not a migration procedure.

For this format, the preview and `status` retain the old record and its hash under `legacy_provenance`, explicitly marked `verified_baseline: false`. `status` reports `detected_mode: migrate` and `migration_required: true`; `installed: false` means no supported versioned installation is recorded. Any later authorized application backs up the exact original metadata bytes and mode through the existing transaction engine. The commit label does not authorize overwriting local files or supply a three-way baseline.

## Existing instructions and conflicts

Adoption places package guidance between `<!-- clo-author:begin -->` and `<!-- clo-author:end -->` in both entrypoints. Existing bytes outside the package section remain project-owned. Edit those local sections directly; edit canonical `framework/` sources to change the package section, then regenerate. Duplicate, malformed, missing, or unexpectedly edited managed sections require reconciliation before replacement. New projects retain fully generated entrypoints.

Resolve exact affected paths in a **new** plan:

| Choice | Meaning |
|---|---|
| `--keep-local PATH` | Keep a conflicting managed input. For legacy entrypoints, explicitly retain surrounding old guidance before composing the package section. |
| `--take-upstream PATH` | Accept the incoming version of that managed/native output. For a specifically identified unprefixed legacy Codex role, accept its retirement; the diff and backup record the removal. |
| `--resolve PATH=FILE` | Use a reviewed merge for a managed input. During adoption/migration, it can also reconcile `PROJECT.md` or surrounding entrypoint text. |

Native output customizations usually belong in the corresponding canonical source; resolving only the generated file would be undone by the next render. Existing project profiles remain protected. Unknown extensions are not deleted. Invalid existing project facts require a merged file with the required fields; the tool does not discard the old document. Legacy instructions require an explicit retain-or-merge choice because old package defaults may conflict with new guidance.

First installation merges missing hook declarations into existing native configuration and preserves unrelated keys, permissions, disabled flags, and changed matchers. Later upgrades retain existing configuration and report changed package defaults for review.

### Resolve duplicate Claude hooks

The normal preview checks the proposed `.claude/settings.json` for overlapping registrations of the same package handler within each event. For example, an older `protect-files.sh` and the current guard can both run on `Edit`. The preview lists the event, matcher and commands under `configuration_actions` and identifies the settings file as a conflict.

```sh
python3 /path/to/clo-author/scripts/apply_clo_author.py plan --source /path/to/clo-author --project '/path/to/Research Project' --hooks deduplicate --stage /tmp/clo-hook-review
```

Review `diffs/.claude/settings.json.diff` and apply the staged plan with its printed hash. The repair keeps an enabled package registration that covers the duplicate's matcher. It removes redundant direct registrations and known forwarding wrappers with verified contents and options. Use the same updater's `rollback` command and the returned backup ID to restore the original settings and permissions. A repeat preview checks the result.

Overlapping custom matchers, changed wrappers and conditional commands can require manual review. To retain the project's registrations deliberately, use `--hooks preserve`. This also preserves absent and disabled configurations. The check covers the shared project settings file. Local overrides, plugins and user-level hooks have their own scopes. Use actual Claude events to verify dispatch.

### Resolve duplicate Codex roles

The normal preview reports unregistered roles that collide with package role names. It compares an unprefixed role such as `.codex/agents/coder.toml` with its managed `clo-coder.toml` replacement. The findings under `configuration_actions` show whether the definition is a verified duplicate. `status` also lists these findings under `codex_role_conflicts`.

```sh
python3 /path/to/clo-author/scripts/apply_clo_author.py plan --source /path/to/clo-author --project '/path/to/Research Project' --roles deduplicate --stage /tmp/clo-role-review
```

Review the role deletions in `diffs/.codex/agents/` and the retained replacements in `comparisons/`. Apply the reviewed plan hash with the ordinary `apply` command. The transaction backs up each original file and records its permissions. Use the returned backup ID with `rollback` to restore it. Repeating `plan` verifies that the role conflicts are resolved.

Automatic repair requires matching names, descriptions and instructions after the known importer formatting and host command conversions. It accepts the package's generated strings and the importer's multiline strings. Extra fields, edited instructions and other TOML layouts require review. During a versioned update, comparison can also use a hash-verified installed role while its managed replacement receives new upstream guidance. Unrelated project roles retain their existing files.

Both `apply_clo_author.py` and `upgrade_project.py` support the option. `--hooks deduplicate --roles deduplicate` can stage both repairs together. The original path-specific `--take-upstream` role-retirement option remains available during adoption or legacy migration.

An existing `.github/workflows/compile-paper.yml` remains project-owned during default adoption. `--paper-ci` explicitly includes that package feature; differing existing content still requires resolution. New scaffolds retain their existing paper-workflow default. Adoption's CI exclusion persists through later package updates.

## Check an existing project

Before applying an update, inspect preserved files alongside the proposed changes. Try the update in a disposable project with representative configuration and synthetic research files. Run the checks below from the updated project's root.

- **Exploration index.** Existing projects keep `explorations/README.md`. Compare its workflow paragraphs with the [current exploration rule](../rules/explorations.md) and the incoming template's `scaffold/explorations/README.md`. Earlier instructions can mention a 60/100 threshold or require a summary and promotion table every time. Preserve the project index and local decisions. If a correction is authorized, reconcile just the outdated guidance. Record diagnostics for inspection or cleaning, summarize estimates and include a Promotion Request table only for manuscript candidates.
- **Promotion history.** If the project has a promotion ledger, check its location with `python3 scripts/project_layout.py show`. Run `python3 scripts/promote.py verify` from the project root and inspect warnings even on exit 0. Run `python3 scripts/promote.py verify --strict` to check the stricter outcome. A warning such as `NO-SCRIPT-HASH` makes strict verification exit 1. Check the original producing run and inputs. Today’s script hash alone cannot identify the version used in an earlier run. Leave unresolved attribution open and preserve the ledger. An append-only correction requires the PI's explicit authorization for that result and operation.
- **Local configuration.** Review custom profiles, permissions, disabled hooks, role conflicts and layout paths. Keep the backup ID from an authorized apply and repeat the preview. Investigate any unexpected changes before continuing. See [recovery](#status-updates-and-recovery) if a transaction was interrupted.

## Check native operation

Start the host in the installed project root. Review the hook commands and [runtime coverage](../runtime/README.md) before trusting them.

1. **Codex.** Review folder trust first. A skill can load while project hooks and roles are unavailable. Then use `/hooks` to inspect the sources and review each new or changed definition. [Codex tracks hook trust separately](https://learn.chatgpt.com/docs/hooks). Preserve disabled and custom settings. Never bypass hook review.
2. **Claude Code.** Review project settings, local overrides and applicable host policy. Natural-language routing may request permission to invoke a skill. For an explicit explanation task you can name `/explain` at the outset. If permission is withheld, stop the affected action and report what remains pending. Do not retry through another route.
3. **Either host.** In a fresh session, run `python3 scripts/hook_status.py` from the project root. Match observations to the current host and session. `matches_package` describes the declaration. Confirm actual execution with native events and matching receipts. A startup receipt alone leaves tool protection unverified. On a disposable project, a harmless edit through a covered native file tool should produce a pre-tool guard receipt and a matching post-tool receipt. Check the individual tool result and file even when the turn reports success.

The installer never grants permission to change raw inputs, promote results or upload a draft. Keep raw inputs immutable. Require explicit PI authorization for a specific promotion and [separate approval for every Overleaf push](../overleaf.md) after showing the exact draft diff, destination and plan.

## Status, updates, and recovery

Use `status --project PROJECT` for the installed source and version, local changes, adapter drift, configuration and path coverage. Native trust and execution need [separate host checks](#check-native-operation). Use the same `plan` and `apply` commands for later updates without adding scaffold flags.

Keep `.clo-author.json` and `.clo-author/baseline/` with the project. Metadata schema 3 records integration ownership and installed file modes as well as upstream and installed content hashes. Mixed entrypoints use generated-registry schema 2. Older tools reject these formats; use the selected current release's tools for updates. Existing schema-2 projects can upgrade without losing their recorded baseline.

**Keep the matching release and backup ID.** A combined adoption has one backup covering framework changes and additions. A scaffold-only transaction covers just its additions. Both use transaction format 3. The original 26.12 tool cannot restore these backups, even on a project that still runs 26.12. Leave the project at its recorded location during recovery. For an authorized rollback, use the original `RELEASE` and `PROJECT` paths and the ID returned by apply.

```sh
python3 "$RELEASE/scripts/apply_clo_author.py" rollback --project "$PROJECT" --backup BACKUP_ID
```

Rollback checks the whole transaction before restoring files. It removes only unchanged research additions with matching creation records, then removes recorded directories only if empty. A new child stays in place with its parents. A later registration in `data/SOURCES.md`, an identity or permission change, or uncertain ownership can block the whole rollback. Preserve the files and inspect the specific conflict. Never clear a journal or discard new research just to retry.

Inspect unfinished `prepared`, `rolling-back` or `recovery-required` records under `.clo-author/upgrades/` before another installation. If an interruption leaves a created path without a confirmed receipt, recovery needs manual review. Recovery records and empty framework directories may remain. An empty destination with only recovery state can retry as `new`. Other directories count as existing work. After a recorded new-project rollback, new user content requires explicit adoption intent. The shared lock coordinates installer processes. Other programs and sync clients can still race with them. See [recovery details](README.md#ancestry-and-recovery).

Existing papers, data, scripts, results, source/promotion ledgers, folder layouts, and Git state are not reorganized. Ingestion, promotion, and compilation still have documented default paths. Review or configure workflows using different locations before running them; installation does not make a general path migration. Open the project in the desired host and review its actual trust/configuration before relying on hooks.
