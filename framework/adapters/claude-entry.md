# clo-author for Claude Code

<!-- Project fields below are generated from PROJECT.md; edit that source. -->
{{PROJECT_METADATA}}

{{CONTRACT}}

## Claude entrypoint

Read `framework/adapters/claude.md` for capability mapping if it is not already loaded. Native skills use `/name`; native research agents keep their existing names. Task-specific rules in `.claude/rules/` are generated from `framework/rules/` and retain their path scopes.

Use `/scaffold` in the template to create a new folder. For existing folders, use `/tools install` from a complete release. On an installed project, `/tools install --scaffold-only` can add missing research paths without a framework update. Preview the requested scope first.

For project setup, edit `PROJECT.md` and `framework/references/domain-profile.md`, or use `/discover interview`. For a paper that exists, compile with `python3 scripts/project_layout.py compile`; talks use `compile --talks --file NAME.tex`. These commands use `project-layout.json`.

Framework authors edit canonical files and run `python3 scripts/sync_adapters.py --write`; `--check` reports stale or customized outputs without changing them. Native hook/settings files and local state are outside that renderer's ownership.
