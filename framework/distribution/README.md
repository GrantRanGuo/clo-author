# Portable distribution and safe upgrades

Start with the [unified local installer](INSTALLATION.md) for new projects, first-time adoption, older Claude layouts, or updates. `scripts/upgrade_project.py` remains available for projects with a supported recorded baseline; its commands below retain their existing interface.

`framework/distribution.json` lists shipped framework files and defaults. `scripts/scaffold_manifest.txt` maps starter files to clean sources under `scaffold/`. The new-project skeleton uses the full mapping. First adoption and explicit completion use a [limited set of missing research paths](INSTALLATION.md#research-groups). Existing data, papers, ledgers, research scripts, local settings, state and mirror connections remain project-owned.

| Operation in the unified installer | Research scope |
|---|---|
| `--mode adopt` | Include eligible missing paths in the installation transaction. `--framework-only` opts out. |
| `--scaffold-only` on a verified installation | Add missing paths with the selected complete release. Keep the installed version, baseline, settings and generated views. |
| Migration or routine upgrade | Report gaps separately in the unstaged preview. Leave research paths alone. |

Use `--scaffold-groups data,explorations,reference` to limit additions on adoption or completion. Retain the same options at staging. See the [preview and apply procedure](INSTALLATION.md#preview-and-apply). The standalone framework updater below cannot plan research additions.

## Maintain the release inventory

Distribution schema 3 accepts individual regular files in `managed`. Add a reviewed path when shipping a new asset. To retire an asset, remove its entry and review the upgrade diff. Missing inputs, symbolic links and hard links stop packaging so a local file cannot double as a release template. The installer accepts earlier directory-based schemas 1 and 2 only for explicit historical baseline reconstruction. Existing project metadata keeps its own version and upgrade path.

Creation and update previews list unselected names under `framework/` and `templates/` in `excluded_extras`. A trailing slash represents a whole unselected folder. This inventory omits the authoring-only scaffold skill, generated registry, known project inputs and build caches. The builder ignores unlisted content regardless of Git status. If an old directory-based release included an extra, an upgrade keeps the local file, flags it as `preserved-legacy-extra` and drops package ownership. Historical baseline objects remain available for recovery.

The `preserve` map initializes project-owned paths from reviewed files in `framework/distribution/`. Edit the project, domain, journal, personal style and ignore templates in `framework/distribution/defaults/` when changing future defaults. Leave project-specific edits in the working files. A new project's optional `--style-profile FILE` imports one reviewed guide. See [profile selection and storage](INSTALLATION.md#writing-profile-for-a-new-project).

The [shared prose guidance](../rules/content-standards.md#journal-of-finance-prose) defines the Journal of Finance default. Keep the optional `prose_fallback` label in `framework/distribution.json` aligned with that guidance for creation previews. The personal template remains uncalibrated.

Seed entries use `destination <- scaffold/destination`. The current package reads only those listed template files; it rejects missing or linked inputs, mixed formats, and duplicate or protected destinations, including case aliases. Historical releases with one project-relative path per line remain readable. Always use the selected release's installer. A new-project plan hashes the manifest and actual template inputs, so later template changes require a fresh plan. Editing an unrelated working exploration index does not change the clean seed payload.

For additions to existing projects, [the path policy](../research_scaffold.py) selects the eligible groups, layout and exclusions. `research_templates` in `scripts/framework_package.py` checks the curated mappings and approved document digests, renders a neutral exploration index and generates the ledger for the verified writer pair. An extra manifest entry alone cannot expand this scope. Keep research paths outside the package allowlist, generated registry, metadata file inventory and baseline. Test both host exports and both installation routes after changes.

Project-specific migration history and development tests are outside the distributed inputs. The source checkout retains evidence separately under `quality_reports/`, with an authoring index at `quality_reports/PROJECT_HISTORY.md`; these records are never copied into projects. Do not replace generic defaults with local project facts or add real research records to `scaffold/`.

New projects include 17 native skills per host and 22 research roles, generated from the same sources. The scaffold workflow stays in the authoring template. Native defaults contain hook declarations, not this developer's permissions or machine settings. Git initialization/commit requires `--git`; `--github` explicitly adds remote creation and push. `--no-git` is the default. The new-project wrapper refuses existing targets. Use the unified installer for existing folders.

## Review a concrete update

Use the upgrade tool from the selected release. Without `--stage`, planning does not write the project or a plan directory:

```sh
python3 /path/to/clo-author/scripts/upgrade_project.py plan \
  --source /path/to/clo-author --project '/path/to/Research Project'
```

To save a candidate, add `--stage /tmp/clo-upgrade-unique`. That directory must be new and outside both source and project. `plan.json` lists decisions and exact before/after hashes; `comparisons/` stores available baseline, local, and incoming variants for conflicts and changed hook defaults. The printed `plan_sha256` identifies the reviewed plan.

Unchanged owned files can take the upstream version. Local-only changes and deliberate deletions stay local. Divergent changes require a decision. Prepare a **new** plan with a scoped choice:

```sh
--keep-local templates/example.md
--take-upstream templates/example.md
--resolve templates/example.md=/path/to/reviewed-merge.md
```

These choices do not replace existing `PROJECT.md`, domain/journal/voice profiles, `.gitignore`, or native settings/configuration. Reconcile customized generated views into their canonical source, or explicitly select the incoming view for that exact path. Unknown native files stay intact; reserved research-role collisions require review. A missing required project input blocks rendering instead of restoring stock content silently.

Project-owned manuscript paths are preserved in `project-layout.json`. An explicitly authorized layout migration can supply `--resolve project-layout.json=/path/to/reviewed.json`; `--take-upstream` cannot replace it. This scoped resolution validates the new layout and regenerates entrypoints and native rule scopes without moving research files. See [project layout](../project-layout.md).

Apply only within the user's authorization, using the digest recorded during review:

```sh
python3 /path/to/clo-author/scripts/upgrade_project.py apply \
  --plan /tmp/clo-upgrade-unique/plan.json --expect-sha256 REVIEWED_PLAN_HASH
```

Do not recompute the digest of a modified plan to bypass a mismatch. Changed source files, local inputs, or staged blobs invalidate the plan. The tool checks all targets, takes backups, and writes the prepared candidate under a project lock. A plan/review-only request does not authorize this application step; an approved upgrade request can.

## Ancestry and recovery

Keep `.clo-author.json` and `.clo-author/baseline/` with the project. Metadata schema 3 records the source version/commit, dirty/unknown state, a fingerprint of managed distribution inputs (including customization defaults), per-file upstream baseline hashes, and separate installed hashes and modes. Schema-2 projects can upgrade using the current tool. Integration records preserve instruction-block ownership and optional CI exclusions. The fingerprint excludes research starter files on every route. Baseline blobs use private permissions. Generation and updates preserve restrictive modes. Filesystem modes on a later Git checkout also depend on Git and the receiving filesystem.

Transaction formats are separate from metadata versions. Ordinary upgrades and earlier installation backups retain their formats. Combined adoption and scaffold-only plans use transaction format 3, with a separate list of research additions and a creation journal. [The research transaction helper](../research_transaction.py) uses exclusive creation and records identity, mode and file hashes. For these backups use [the matching release's unified rollback](INSTALLATION.md#status-updates-and-recovery), even if the destination has an older installer. A changed ledger blocks the whole recovery. Later children keep their directories. A path whose creation cannot be confirmed needs manual inspection.

Backups are local under `.clo-author/upgrades/BACKUP_ID/`. The tool records exact old bytes/modes, an immutable `transaction.json`, and an operational `journal.json`. The backup ID contains the transaction digest. The same local directory contains `upgrade.lock` and ignores its contents independently of the project's root ignore rules.

```sh
python3 /path/to/clo-author/scripts/upgrade_project.py rollback \
  --project '/path/to/Research Project' --backup BACKUP_ID
```

Rollback validates transaction and backup hashes and refuses to overwrite edits made since the update. Ordinary apply failures attempt restoration; retained `recovery-required` journals identify cases needing inspection. After interruption, use the recorded backup and verify the actual files before dependent work. Backups remain available after rollback. The lock coordinates this tool's writers; hash checks cannot prevent every race with arbitrary external programs or guarantee atomic multi-file updates across an OS crash.

Shared-source projects without a recorded baseline require `--baseline OLD_DISTRIBUTION`, explicitly identifying a supported old distribution with a complete manifest. A commit label is insufficient. Unknown metadata schemas are rejected. Projects predating the shared `framework/` layout use the unified installer's explicit migration path, with per-file choices. This does not claim automatic conversion of every historical Claude project.

The unified installer recognizes the historical five-field provenance record, with an optional note, when the legacy layout is present and no modern baseline is claimed. It reports migration required and retains the unverified provenance in the preview; the ordinary transaction backup preserves the original record on application. See [supported legacy metadata](INSTALLATION.md#destination-modes) for the exact format. The standalone upgrade tool still requires shared sources and a verified baseline.

## Native configuration and verification

The update preview checks unregistered Codex roles against managed replacements. `--roles deduplicate` stages removal of verified imports with transaction backups. Definitions with custom behavior remain conflicts for review. See the [role repair procedure](INSTALLATION.md#resolve-duplicate-codex-roles).

Updates preserve existing native configuration and deliberate deletions. The preview reports changed upstream hook definitions and checks the project's Claude settings for duplicate registrations of the same package handler. Use `--hooks deduplicate` to stage verified removals or `--hooks preserve` to retain an intentional overlap. See the [hook repair procedure](INSTALLATION.md#resolve-duplicate-claude-hooks) for review, apply and rollback. Verify native dispatch in the host. See `framework/runtime/README.md` for enforcement coverage and limits.

Local adapter regeneration remains `python3 scripts/sync_adapters.py --write`; it does not fetch an upstream release or perform an upgrade. Use `--check` to inspect current parity without writing.
