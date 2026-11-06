# Scaffold gotchas

- Python 3.9+ and a POSIX filesystem are required. The Bash wrapper passes literal arguments to the standard-library implementation; rsync is not required.
- Spaces and ordinary quotes in names are supported. Dot/dot-dot names, slashes, backslashes, control characters, symlink roots, and existing targets are rejected.
- The actual working-tree content hash and Git dirty state are recorded separately from the commit. No commit is needed to make provenance honest.
- New-project seeds are exact files. Missing manifest inputs fail before publishing a target. The template-only scaffold source is excluded by the versioned distribution manifest.
- Local permissions, state, mirror links, and existing research files are not copied. Native hook defaults still require host trust; a generated file is not proof that a hook ran.
- Existing project folders use the unified installer's adoption, migration, or verified-baseline update path. Never recreate --force by deleting or overwriting the destination.
