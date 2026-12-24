# Clean new-project templates

Only files explicitly mapped in `scripts/scaffold_manifest.txt` become new-project seed files. The left side is the destination in a new project; the right side is the corresponding file under this directory. There is no recursive copy and no fallback to the author's working files if a mapped template is missing.

Keep these templates project-independent: empty research indices and ledgers, generic examples, and no real project names, findings, paths, credentials, or migration records. Edit reusable seed content here. Working `explorations/`, `data/`, `reference/` and `coauthor_meetings/` files are not template inputs.

`framework/distribution.json` separately owns shared code and customization defaults. Those defaults must also stay generic. Installed project configuration and research are preserved by ordinary updates. Neither the `scaffold/` source tree nor its seed content is overlaid on an existing project by an update.

Tests use disposable generic fixtures. Local migration history remains outside both package input sets, indexed at `quality_reports/PROJECT_HISTORY.md`. The complete development checkout can contain such records; the installer does not distribute the whole checkout.
