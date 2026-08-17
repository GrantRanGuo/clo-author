# Promotions Ledger

Every file in `manuscript/tables/` and `manuscript/figures/` must have an **active** row here.
Rows are appended by `scripts/promote.py` (invoked via `/promote`) -- the PI's decision to move a
result from `explorations/` into the manuscript. See `.claude/rules/explorations.md`.

- **status:** `active` (file present, hash must match) or `revoked` (file removed)
- **sha256:** checksum of the promoted file at promotion time; `promote.py verify` re-checks it
- **script / commit:** what produced the source and the repo commit at promotion (`+dirty` = uncommitted changes)

| date | status | target | source | script | commit | sha256 | reason |
|---|---|---|---|---|---|---|---|
