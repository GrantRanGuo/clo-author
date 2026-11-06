# Install and update local projects

Use the selected local release's `scripts/apply_clo_author.py`. It detects a new project, first-time adoption, a supported older Claude layout, or a versioned update. Both hosts use the same planner and recovery engine. Installation performs no download, Git write, native host invocation, or global configuration change.

## Preview and apply

```sh
python3 /path/to/clo-author/scripts/apply_clo_author.py plan --source /path/to/clo-author --project '/path/to/Research Project'
```

Without `--stage`, the destination is read-only. Add `--stage /tmp/clo-install-review` to save a candidate in a new directory outside source and destination. The summary identifies the operation, conflicts, and file count. `--json` prints the full plan. The stage contains `plan.json`, proposed content blobs, per-file `diffs/`, and `comparisons/` for overlaps. It can contain private project configuration; keep it local. Record the printed `plan_sha256` during review.

```sh
python3 /path/to/clo-author/scripts/apply_clo_author.py apply --plan /tmp/clo-install-review/plan.json --expect-sha256 REVIEWED_PLAN_HASH
```

Application requires a conflict-free plan whose source, destination, and staged bytes still match. An authorized installation/update can include preview, review, and application; do not ask for the same approval again. A request only to inspect or prepare a plan does not authorize application. If inputs change, prepare and review a new plan rather than substituting a new digest for the old approval.

## Destination modes

| Detected operation | Behavior |
|---|---|
| `new` | Missing or empty directory: create both adapters, the research skeleton, and version records. `--name`, `--field`, and `--institution` supply facts. The destination basename is the default name. |
| `adopt` | Existing research without package ancestry: add framework files and compose entrypoints while preserving research, state, and unrelated native files. No new research seeds or paper CI workflow are copied by default. |
| `migrate` | Older Claude layout with `CLAUDE.md`, both workflow/agent rule files, and the `new-project` skill: expose overlaps for explicit resolution. These markers identify a compatible layout, not ownership or an exact historical version. |
| `upgrade` | Valid recorded ancestry: compare old package, current local, and selected incoming content. Reuse the established three-way updater. |

`--mode new|adopt|migrate|upgrade` asserts intent and refuses a mismatch. Malformed metadata, unsupported schemas, and missing/corrupt claimed baselines never silently become adoption. An older shared-source project without a recorded baseline may supply `--baseline /path/to/old-distribution`; a version string or commit label alone does not supply the old bytes. Distribution schema 1 is accepted only in this explicit baseline role. Install/update sources use distribution schema 2 with all required current runtime files.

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

First installation merges missing hook declarations into existing native configuration and preserves unrelated keys, permissions, disabled flags, and changed matchers. The same command is not added again under a broader matcher. `--hooks preserve` retains existing configuration, including its absence; malformed retained settings are reported as configuration errors in the plan and status. Invalid incoming hook defaults prevent planning. Neither option enables native trust. Later upgrades preserve configuration and report changed package hook defaults for a separate configuration edit.

An existing `.github/workflows/compile-paper.yml` remains project-owned during default adoption. `--paper-ci` explicitly includes that package feature; differing existing content still requires resolution. New scaffolds retain their existing paper-workflow default. Adoption's CI exclusion persists through later package updates.

## Status, updates, and recovery

```sh
python3 /path/to/clo-author/scripts/apply_clo_author.py status --project '/path/to/Research Project'
python3 /path/to/clo-author/scripts/apply_clo_author.py rollback --project '/path/to/Research Project' --backup BACKUP_ID
```

Use the same `plan`/`apply` commands for later updates. A repeated unchanged installation produces an unchanged upgrade plan. `status` reports source/version, changes since installation, adapter drift, configuration presence, and default workflow paths. It does not probe a host or establish native trust/execution.

Keep `.clo-author.json` and `.clo-author/baseline/` with the project. Metadata schema 3 records integration ownership and installed file modes as well as upstream and installed content hashes. Mixed entrypoints use generated-registry schema 2. Older tools reject these formats; use the selected current release's tools for updates. Existing schema-2 projects can upgrade without losing their recorded baseline.

Every application uses the shared project lock and exact before/after backups. Rollback refuses to overwrite later edits. Journals and transaction hashes stay under `.clo-author/upgrades/`; see [recovery details](README.md#ancestry-and-recovery). A failed setup or rolled-back new creation may leave empty directories and recovery records. After unfinished transactions are ruled out, retrying a destination with no user files remains `new`. Later user files after a recorded new-project rollback require explicit adoption intent; a setup failure before any journal exists leaves no recorded intent, so later user files follow ordinary existing-project classification. Retained `prepared` or `recovery-required` transactions must be inspected or rolled back before another installation. File operations are not an OS-wide atomic transaction and do not exclude arbitrary external writers.

Existing papers, data, scripts, results, source/promotion ledgers, folder layouts, and Git state are not reorganized. Ingestion, promotion, and compilation still have documented default paths. Review or configure workflows using different locations before running them; installation does not make a general path migration. Open the project in the desired host and review its actual trust/configuration before relying on hooks.
