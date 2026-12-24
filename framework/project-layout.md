# Project-owned manuscript paths

`project-layout.json` is project configuration. Installation supplies defaults; ordinary upgrades preserve the project's file. Shared functions read it at runtime, so a project does not need forks of the sync, promotion, protection, compilation, dashboard or coherence code for a different manuscript directory.

```json
{
  "schema_version": 1,
  "manuscript": {
    "directory": "manuscript",
    "main": "main.tex",
    "tables": "tables",
    "figures": "figures",
    "talks": "talks",
    "bibliography": "Bibliography_base.bib"
  }
}
```

`directory` and `bibliography` are relative to the project root. The other paths are relative to `directory`. All six fields are required. `PROMOTIONS.md` and `latexmkrc` are derived within the manuscript directory. Paths may contain spaces and nested directories, but cannot traverse symlinks, contain hidden components, escape the project, or select reserved areas such as data, explorations and framework sources. Table, figure and talk directories must be disjoint. Malformed configuration stops affected operations; absence retains the historical defaults above.

Inspect the effective paths with `python3 scripts/project_layout.py show`. Compile a requested existing manuscript with `python3 scripts/project_layout.py compile`; use `--dry-run` to inspect the command. For a talk, supply `compile --talks --file NAME.tex`. The helper runs latexmk in the configured directory using an argument list. It does not move files or rewrite LaTeX references. Project-specific bibliography inputs and `latexmkrc` remain project-owned.

For links inside a deck, run `python3 scripts/project_layout.py show --relative-to "manuscript/quarto"` with the actual, existing source directory relative to the project root. Only the returned `paths` change their base. For example, a default deck there sees `../figures` and `../../Bibliography_base.bib`. Use the printed paths in the source. Keep layout settings project-relative and check that each asset exists. This read-only option does not change compilation or verify citations and figures.

The dashboard validates the configuration but skips linked file locations through its own local-only inventory checks. Write, sync and compilation workflows reject linked locations. The configuration file itself is always read through a no-follow descriptor with identity checks. Result directory names also cannot overlap the opposite logical alias or manuscript path prefix, which keeps promotion targets unambiguous.

## Setup and migration

Keep this small file in project version control. Do not edit shared Python functions or generated adapters to change a path. The file is protected from ordinary agent edits because changing it changes result-protection boundaries. An explicitly authorized setup or migration can prepare a validated JSON file outside the project and pass `--resolve project-layout.json=/absolute/path/to/reviewed.json` to the staged installer. Review and apply the resulting exact plan under the normal installation workflow. `--take-upstream` cannot replace project-owned configuration. Ordinary upgrades preserve it, including when defaults evolve.

The installer validates the selected configuration before applying it and regenerates native entrypoints with the effective paths. It does not copy or relocate manuscript files. Match the existing directory names and capitalization when migrating an established project. Moving an existing promotion ledger or changing its target paths needs a separate, explicit migration with provenance checks. Preserve project-specific research rules; replace only path adaptations that the configuration supersedes.

## Protection and Overleaf

Runtime hooks protect both the default result locations and configured tables, figures and promotion ledger. Promotion commands use the configured ledger and result directories; `tables/` and `figures/` remain logical target aliases. These hooks retain their documented bounded coverage; configuration is not a substitute for host filesystem permissions.

`python3 scripts/overleaf_sync.py template` prints an offline starter mapping using these paths. Add the exact source dependencies required by the paper. Changing the layout invalidates an existing prepared push. Every Overleaf push still requires explicit PI authorization for that exact draft and destination, including retries; configuration, installation or a passing review never supplies that authorization. See `framework/overleaf.md`.
