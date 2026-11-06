# Framework source and generated adapters

Edit shared research guidance here, then run:

```bash
python3 scripts/sync_adapters.py --check
python3 scripts/sync_adapters.py --write
```

`--write` updates only unchanged managed exports or new targets. Modified native files are customization conflicts and remain untouched; reconcile them into the canonical source before regenerating. Do not bypass a conflict by deleting a custom file or editing recorded hashes. Initial migration uses a captured baseline through `--bootstrap`; ordinary use does not.

| Editable source | Native view |
|---|---|
| `PROJECT.md`, contract, entrypoint templates | `CLAUDE.md`, `AGENTS.md` |
| `manifest.json` skill metadata and `skills/<name>/workflow.md` / resources | `.claude/skills/<name>/`, `.agents/skills/<name>/` |
| `manifest.json` role metadata and `agents/<name>.md` | `.claude/agents/<name>.md`, `.codex/agents/clo-<name>.toml` |
| `rules/*.md` including path frontmatter | `.claude/rules/*.md`; Codex loads shared rules explicitly |
| `references/*.md` | `.claude/references/*.md` compatibility views |

`generated-manifest.json` records the source and digest of each managed export. It is machine-maintained. `manifest.json` contains the declared skill/role set and host-specific metadata, declaring Claude capabilities and model inheritance while omitting unsupported Codex skill fields.

Domain/voice profiles in `references/` and facts in `PROJECT.md` are project customizations. They are never overwritten by the renderer. Native custom edits are detected, not discarded. Local settings, hooks, state, credentials, research outputs, and unrelated user files are outside renderer ownership. Versioned upstream upgrades use `scripts/upgrade_project.py`; see `distribution/README.md` for staged comparisons, reviewed hashes, backups, rollback, and supported baseline formats.

Authorization is defined in `CONTRACT.md`, role dependencies in `rules/permissions.md`, and thresholds/statuses/weights in `rules/quality.md`. Skills refine the requested task; they do not add duplicate approvals. Review execution and isolation use `skills/review/references/review-contract.md`. Hook implementation and native verification are recorded separately in the Step 2 implementation report.

Codex's external-agent importer can also read `.claude/agents/` and create
unprefixed native roles, independently of this renderer. Maintain this migrated
project through its canonical sources and keep its project setup out of later
Claude imports. When unexpected copies appear, use the native import history and
file hashes to establish ownership before recovery; preserve custom content.
Automatic import preferences belong to the user and may affect other projects.
