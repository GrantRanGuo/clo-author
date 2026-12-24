# Clean research templates

The [scaffold manifest](../scripts/scaffold_manifest.txt) maps each new-project seed destination to a specific file under this directory. The installer uses those files directly. It never copies this tree recursively or falls back to the author's working files.

For existing projects, [first adoption and explicit completion](../framework/distribution/INSTALLATION.md#research-groups) use a smaller set. Only missing paths qualify. The installer can use the three reviewed documents for explorations, reference verification and coauthor meetings, plus empty placeholders in eligible new leaf directories. It gives the exploration index a neutral history notice. It generates `data/SOURCES.md` separately for a recognized writer pair. Existing ledgers remain untouched.

Do not add placeholders in existing raw or result trees. A missing raw, table or figure directory is created empty on these routes. Example bibliography entries, build settings, sample work and promotion history stay outside the additions. Adding a mapping alone never expands eligibility.

Keep these templates project-independent: empty research indices and ledgers, generic examples, and no real project names, findings, paths, credentials, or migration records. Edit reusable seed content here. Working `explorations/`, `data/`, `reference/` and `coauthor_meetings/` files are not template inputs.

`framework/distribution.json` separately owns shared code and customization defaults. Those defaults must also stay generic. Ordinary updates preserve existing research and leave missing folders alone. Run the complete release's unified installer for `--scaffold-only`. The template source tree stays in the release.

Tests use disposable generic fixtures. Local migration history remains outside both package input sets, indexed at `quality_reports/PROJECT_HISTORY.md`. The complete development checkout can contain such records; the installer does not distribute the whole checkout.
