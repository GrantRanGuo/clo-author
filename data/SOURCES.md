# Data Sources Ledger

One row per data source, per `.claude/rules/data-sourcing.md`. Mirror data is read in place
(`data/mirror/...`, read-only). `data/raw/` files are registered with a SHA-256 at arrival and
never edited. Only `data/cleaned/` is editable, and only by scripts.

| source | origin | path / URL | acquired | sha256 (raw files) | license / access | note |
|---|---|---|---|---|---|---|
