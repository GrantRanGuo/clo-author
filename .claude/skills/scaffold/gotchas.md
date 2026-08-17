# Scaffold Skill -- Gotchas

- The copy reflects the **working tree** of clo-author, not the last commit. The script warns if there are uncommitted changes; commit first if you want `.clo-author.json` to be an honest provenance stamp.
- Project names may contain spaces (the user's Projects folder uses them). Always quote the name. `--github` slugifies it (`"CEO Pay"` -> `ceo-pay`) for the repo name only; the folder keeps the original name.
- macOS ships `openrsync`, not GNU rsync. The script avoids GNU-only flags (`--ignore-missing-args`, `--info`). Keep it that way if editing.
- `.claude/skills/scaffold` is excluded via a `!` line in the manifest. If you add other clo-author-only skills or files under a copied directory, exclude them the same way.
- The scaffolded project's `.claude/settings.json` hooks reference `$CLAUDE_PROJECT_DIR`, so they work from any location without edits.
- A non-empty target is refused unless `--force`; `--force` overlays (overwrites same-named files) but never deletes existing files.
