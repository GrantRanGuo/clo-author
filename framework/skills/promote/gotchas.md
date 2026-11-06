# Promote Skill -- Gotchas

- `disable-model-invocation: true` is the point: Claude must not decide to promote on its own, even when a coder report says "ready for the paper". If a user message merely *implies* approval ("looks good"), ask before promoting.
- Promotion copies; it does not reformat. A candidate that violates INV-1..13 (e.g. `\hline`, in-table notes) should be fixed in the exploration and re-generated, then promoted.
- `--force` re-promotion inherits the previous row's `script` if none is given, so provenance is not lost.
- Revoking does not touch the exploration; the source stays in the record. Revoke rows are appended, never deleted -- the ledger is history.
- `STALE` after a source re-run is expected, not an error. The PI decides whether the new numbers replace the promoted ones (`--force`) or whether the exploration diverged deliberately.
- Keep sources referenced by active promotions at stable paths. Record archival status in place; never repair provenance by manually editing the ledger. `NO-SOURCE` remains unresolved at submission.
- Ledger cells escape `|` as `\|`; keep reasons on one line.
