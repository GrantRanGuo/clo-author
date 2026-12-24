# Tools Skill -- Gotchas

- Use `scripts/project_layout.py compile` with project-specific `latexmk` settings for papers and Beamer.
- `validate-bib` checks citation keys against the configured bibliography and inspects verification records. A key match alone cannot establish support for a claim.
- `/tools journal` builds the research timeline. Use `/submit target` for journal recommendations.
- Commit requests use the applicable checks in `framework/rules/quality.md`; readiness does not authorize unrelated push, PR, or merge actions.
- The lint subcommand is advisory (exit 0 always). It catches grep-able violations; the coder-critic handles judgment calls.
- `changed_files` counts framework changes separately from additions in `research_scaffold`. Zero framework changes can accompany a nonempty `--scaffold-only` plan. Check the requested groups, blocked paths and warnings.
- A framework-only first adoption needs `--framework-only` at both preview and staging. An ordinary `upgrade` preserves omitted research paths. Use the matching complete release for additions and recovery. Never replace a host directory wholesale.
- A Claude hook overlap in `.claude/settings.json` can be resolved with `plan --hooks deduplicate`. Review the settings diff and apply its plan hash. Custom overlaps require inspection. Use `--hooks preserve` to retain intentional registrations. See [the repair procedure](../../../framework/distribution/INSTALLATION.md#resolve-duplicate-claude-hooks).
- For duplicate imported Codex roles, use `plan --roles deduplicate`. Review the role diffs and apply their plan hash. The updater verifies the complete supported definition and backs up each removed file. Custom variants require review. See [the role repair procedure](../../../framework/distribution/INSTALLATION.md#resolve-duplicate-codex-roles).
- Never stage `.env`, credentials, or `.claude/state/` files in commits.
