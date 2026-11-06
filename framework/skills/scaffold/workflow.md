# Scaffold — New Research Project

Create a new research project from this template. The native scaffold skill and authoring wrapper stay in the template; projects receive both hosts, shared sources, the upgrader, and research skeleton files.

**Input:** `$ARGUMENTS` — project name, optional destination, field, institution, and explicitly requested Git options. Use facts already supplied. Ask only for a missing name or a consequential unresolved destination; optional field/institution can remain placeholders.

## Create the project

Run `bash scripts/new_research_project.sh "Project Name" [options]`. The destination defaults to the template's parent or configured `CLO_PROJECTS_DIR`; `--dest` selects another existing parent. Quote arguments and pass them without shell evaluation. A read-only `--dry-run` shows the exact file count and destination. An authorized creation can proceed after these checks without another package approval gate.

The helper validates the complete distribution, constructs a staged project, and publishes it only after native generation succeeds. It rejects symlink destinations, unsafe names, missing source files, and every existing target. There is no force-overlay option.

For an explicit destination path, an existing empty folder, or a shared install/update interface, use `scripts/apply_clo_author.py plan --source SOURCE --project PROJECT` and its staged apply workflow in `framework/distribution/INSTALLATION.md`. Populated projects use adoption or legacy migration; do not work around the wrapper's refusal by removing their files.

Git is opt-in: use `--git` only when Git initialization and the initial commit are authorized. `--github[=private|public]` also creates and pushes a remote, so it requires explicit publication authorization. Default creation and `--no-git` perform neither action.

## Distribution and project inputs

`framework/distribution.json` defines package-owned inputs and clean native defaults. `scripts/scaffold_manifest.txt` lists exact new-project seed files. No directory copy sweeps up local datasets, mirror configuration, credentials, custom native files, or existing research outputs. New projects start with empty source/promotion ledgers and clean hook defaults; configure any mirror explicitly in that project.

`PROJECT.md` receives the supplied name, field, and institution; both host entrypoints are generated from it. `.clo-author.json` records versioned ancestry, actual package content hashes, and whether the source has uncommitted changes. Keep `.clo-author/baseline/` with the project for future upgrades and relocation. A dirty source is represented honestly and does not require an unrequested commit.

## Report and continue

Report the created path, file count, provenance, and any failed optional Git operation. Open the new project in the selected host and review native project/hook trust before claiming protection. Both hosts can invoke discovery interview (`/discover interview` in Claude, the corresponding named skill in Codex) or use directly edited project facts. Use `/tools upgrade` for staged framework updates, and `/new-project` for research work inside the created project.
