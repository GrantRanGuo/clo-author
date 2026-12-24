# Scaffold — New Research Project

Create a new research project from this template. The native scaffold skill and authoring wrapper stay in the template; projects receive both hosts, shared sources, the upgrader, and research skeleton files.

Use `$ARGUMENTS` for the project name, optional destination, field, institution, explicitly selected style guide and requested Git options. Use facts already supplied. Ask only for a missing name or a consequential unresolved destination. Optional field and institution can remain placeholders.

## Choose the destination first

Use this wrapper only for a **new folder**. For an existing path or an explicit destination path, follow `/tools install` and `framework/distribution/INSTALLATION.md` from the selected complete release. Check `status --project PROJECT` before choosing a path.

- An empty folder uses `--mode new`. First adoption in a populated folder includes safe missing research directories and starter files. Use `--mode adopt --framework-only` when the user requests only the framework.
- For a verified installation missing research folders, offer `/tools install --scaffold-only`. For just the data, exploration and literature folders, add `--scaffold-groups data,explorations,reference`. Preserve the installed version and report any held paths. A routine upgrade leaves these gaps alone.
- Follow migration or recovery guidance when indicated. Never remove existing files to make the wrapper accept a destination. Keep preview-only requests read-only.

## Create the project

Run `bash scripts/new_research_project.sh "Project Name" [options]`. The destination defaults to the template's parent or configured `CLO_PROJECTS_DIR`. Use `--dest` to select another existing parent. Quote arguments and pass them without shell evaluation. A read-only `--dry-run` shows the file count, destination, excluded package extras and style selection. An authorized creation can proceed after these checks without another package approval gate.

New manuscripts default to Journal of Finance prose with an uncalibrated personal template. Pass `--style-profile "Reviewed voice.md"` only when the user selects a specific Markdown guide for this new project. Review its contents for sharing, including quoted passages and source paths. The guide becomes a local copy in `framework/references/personal-style-guide.md` and its generated Claude view. Both are project files that may be shared with collaborators. Never infer a selection from another project's guide. See `framework/distribution/INSTALLATION.md` for the same option in staged creation.

The helper validates the complete distribution, constructs a staged project, and publishes it only after native generation succeeds. It rejects symlink destinations, unsafe names, missing source files, and every existing target. There is no force-overlay option.

Git is opt-in: use `--git` only when Git initialization and the initial commit are authorized. `--github[=private|public]` also creates and pushes a remote, so it requires explicit publication authorization. Default creation and `--no-git` perform neither action.

## Distribution and project inputs

`framework/distribution.json` lists each shipped package file and maps editable project defaults to curated release files. `scripts/scaffold_manifest.txt` separately maps research starter files using `destination <- scaffold/destination`. Missing or linked inputs stop creation. Working project settings, profiles, research indices and migration reports stay local. New projects start with empty exploration indices, source and promotion ledgers and clean hook defaults. Configure any mirror explicitly in that project.

`PROJECT.md` receives the supplied name, field, and institution; both host entrypoints are generated from it. `.clo-author.json` records versioned ancestry, actual package content hashes, and whether the source has uncommitted changes. Keep `.clo-author/baseline/` with the project for future upgrades and relocation. A dirty source is represented honestly and does not require an unrequested commit.

## Report and continue

Report the created path, file count, provenance, and any failed optional Git operation. Open the new project in the selected host and review native project/hook trust before claiming protection. Use `/discover interview` or edit the project facts directly. Use `/tools upgrade` for staged framework updates and `/new-project` for research inside the created project.
