# Freeze Skill -- Gotchas

- Freeze paths are relative to project root. `/freeze manuscript/` means `$PROJECT_ROOT/manuscript/`.
- `.claude/` is always editable regardless of freeze -- you can't lock yourself out of configuration.
- Freeze doesn't affect Read or Bash -- you can always read and run commands, just not edit files outside allowed paths.
- Multiple paths: `/freeze manuscript/ scripts/` allows both directories.
- Session-scoped means it survives `/compact` but not conversation end.
