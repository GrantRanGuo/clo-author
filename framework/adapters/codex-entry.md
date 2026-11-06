# clo-author for Codex

<!-- Project fields below are generated from PROJECT.md; edit that source. -->
{{PROJECT_METADATA}}

{{CONTRACT}}

## Codex entrypoint

Read `framework/adapters/codex.md` for capability mapping if it is not already loaded. Skills are under `.agents/skills/` and use `$name`; research roles are under `.codex/agents/` with the `clo-` prefix. Load only the rules selected by the routing table above. Verify actual tools and roles instead of assuming Claude interfaces are callable.

For project setup, edit `PROJECT.md` and `framework/references/domain-profile.md`, or use `$discover interview`. For a paper that exists, compile with `cd manuscript && latexmk main.tex`; talks use the corresponding talk directory and source file.

Framework authors edit canonical files and run `python3 scripts/sync_adapters.py --write`; `--check` reports stale or customized outputs without changing them. Native hook/settings files and local state are outside that renderer's ownership. Hook setup, coverage, and session state are documented in `framework/runtime/README.md`; versioned upstream upgrades are documented in `framework/distribution/README.md`.
