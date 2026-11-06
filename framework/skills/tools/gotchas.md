# Tools Skill -- Gotchas

- `latexmk` handles multi-pass compilation automatically -- don't run xelatex/biber manually unless debugging.
- `validate-bib` checks for common issues but doesn't verify that citation keys match the .bib file.
- Journal selection (`/tools journal`) reads journal-profiles.md -- if the target field isn't profiled, results will be generic.
- Commit requests use the applicable checks in `framework/rules/quality.md`; readiness does not authorize unrelated push, PR, or merge actions.
- The lint subcommand is advisory (exit 0 always). It catches grep-able violations; the coder-critic handles judgment calls.
- `upgrade` stages per-file baseline/local/incoming comparisons. Apply requires the reviewed plan hash; local configuration, research files, and unrelated custom files are preserved. Never replace a host directory wholesale.
- Never stage `.env`, credentials, or `.claude/state/` files in commits.
