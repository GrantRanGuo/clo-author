# Portable distribution and safe upgrades

Start with the [unified local installer](INSTALLATION.md) for new projects, first-time adoption, older Claude layouts, or updates. `scripts/upgrade_project.py` remains available for projects with a supported recorded baseline; its commands below retain their existing interface.

`framework/distribution.json` declares package-owned inputs and project customization defaults. `scripts/scaffold_manifest.txt` lists exact research seed files for **new** projects. Existing data, papers, ledgers, research scripts, local settings/state, mirror connections, and unrelated files are never upgrade destinations. Canonical framework code and declared utility scripts can be updated; they are distinct from a project's research scripts.

New projects include 17 native skills per host and 22 research roles, generated from the same sources. The scaffold workflow stays in the authoring template. Native defaults contain hook declarations, not this developer's permissions or machine settings. Git initialization/commit requires `--git`; `--github` explicitly adds remote creation and push. `--no-git` is the default. The scaffold refuses existing targets; no force overlay exists.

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

Apply only within the user's authorization, using the digest recorded during review:

```sh
python3 /path/to/clo-author/scripts/upgrade_project.py apply \
  --plan /tmp/clo-upgrade-unique/plan.json --expect-sha256 REVIEWED_PLAN_HASH
```

Do not recompute the digest of a modified plan to bypass a mismatch. Changed source files, local inputs, or staged blobs invalidate the plan. The tool checks all targets, takes backups, and writes the prepared candidate under a project lock. A plan/review-only request does not authorize this application step; an approved upgrade request can.

## Ancestry and recovery

Keep `.clo-author.json` and `.clo-author/baseline/` with the project. Metadata schema 3 records the source version/commit, dirty/unknown state, a fingerprint of the managed distribution inputs (including customization defaults), per-file upstream baseline hashes, and separate installed hashes/modes. Schema-2 projects can upgrade using the current tool. Integration records preserve instruction-block ownership and optional CI exclusions; older tools reject unsupported formats. The fingerprint excludes research seed files used only when creating a project. A retained local variant is never represented as the installed upstream bytes. Baseline blobs use private permissions; generation and update preserve restrictive input/existing-view modes. Filesystem modes on a later Git checkout also depend on Git and the receiving filesystem.

Backups are local under `.clo-author/upgrades/BACKUP_ID/`. The tool records exact old bytes/modes, an immutable `transaction.json`, and an operational `journal.json`. The backup ID contains the transaction digest. The same local directory contains `upgrade.lock` and ignores its contents independently of the project's root ignore rules.

```sh
python3 /path/to/clo-author/scripts/upgrade_project.py rollback \
  --project '/path/to/Research Project' --backup BACKUP_ID
```

Rollback validates transaction and backup hashes and refuses to overwrite edits made since the update. Ordinary apply failures attempt restoration; retained `recovery-required` journals identify cases needing inspection. After interruption, use the recorded backup and verify the actual files before dependent work. Backups remain available after rollback. The lock coordinates this tool's writers; hash checks cannot prevent every race with arbitrary external programs or guarantee atomic multi-file updates across an OS crash.

Shared-source projects without a recorded baseline require `--baseline OLD_DISTRIBUTION`, explicitly identifying a supported old distribution with a complete manifest. A commit label is insufficient. Unknown metadata schemas are rejected. Projects predating the shared `framework/` layout use the unified installer's explicit migration path, with per-file choices. This does not claim automatic conversion of every historical Claude project.

The unified installer recognizes the historical five-field provenance record, with an optional note, when the legacy layout is present and no modern baseline is claimed. It reports migration required and retains the unverified provenance in the preview; the ordinary transaction backup preserves the original record on application. See [supported legacy metadata](INSTALLATION.md#destination-modes) for the exact format. The standalone upgrade tool still requires shared sources and a verified baseline.

## Native configuration and verification

Existing hook configuration is preserved, including deliberate deletions. Changed upstream hook definitions produce a configuration review action; already-matching local hooks do not produce a repeated action. A successful file update is not proof of native discovery or hook execution. Review the resulting configuration and trust status in each host; never change global trust or permission settings to bypass a check. See `framework/runtime/README.md` for enforcement coverage and limits.

Local adapter regeneration remains `python3 scripts/sync_adapters.py --write`; it does not fetch an upstream release or perform an upgrade. Use `--check` to inspect current parity without writing.
