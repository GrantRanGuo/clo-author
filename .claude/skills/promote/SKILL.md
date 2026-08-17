---
name: promote
description: PI-only gate that moves a table or figure from explorations/ into manuscript/ (copy + SHA-256 ledger row in manuscript/PROMOTIONS.md). Also revoke, verify, and list promotions. Use when the PI says "promote this table/figure", "put this result in the paper", "/promote", or "check the promotions ledger".
argument-hint: "<source-under-explorations> --reason \"...\" [--as tables/..|figures/..] [--script <path>] [--force] | revoke <target> | verify [--strict] | list"
allowed-tools: Read,Bash,Glob
user-invocable: true
disable-model-invocation: true
---

# Promote -- Move a Result from Explorations into the Manuscript

Implements the promotion gate in `.claude/rules/explorations.md`: **explorations are the record; the manuscript is the claim.** Only the PI invokes this skill. Agents (Coder, Writer, ...) list *Promotion Requests* in their reports and stop there.

**Input:** `$ARGUMENTS` -- passed straight through to `scripts/promote.py`.

---

## Subcommands

| Command | Effect |
|---|---|
| `/promote <source> --reason "..." [--as <target>] [--script <path>]` | Copy `explorations/.../output/...` → `manuscript/tables|figures/...`, append an `active` ledger row with SHA-256 |
| `/promote <source> ... --force` | Replace an existing, different manuscript file (new row; previous stays in history) |
| `/promote revoke <target> [--reason "..."]` | Delete `manuscript/<target>`, append a `revoked` row |
| `/promote verify [--strict]` | Ledger ↔ files ↔ sources check; exit 1 on FAIL (`MISSING`, `MODIFIED`, `UNLEDGERED`); `--strict` also fails on WARN (`STALE`, `NO-SOURCE`, `NO-SCRIPT`) |
| `/promote list` | Active promotions with source, short hash, reason |

`<target>` is relative to `manuscript/` and must start with `tables/` or `figures/`; default is `tables/<basename>` for `.tex` and `figures/<basename>` for images.

---

## Workflow

1. **Run the script exactly as asked** -- do not add `--force` unless the PI wrote it. If `--reason` is missing, ask for a one-line reason (it is recorded permanently); do not invent one.
   ```bash
   python3 scripts/promote.py add <source> --reason "<reason>" [--as ...] [--script ...]
   ```
2. **If the script refuses** (target exists and differs), show the refusal verbatim and ask whether to `--force`. Never delete or edit the manuscript file yourself.
3. **If `--script` was not given**, look in the source exploration's `results_summary.md` / README for the producing script and *suggest* it; the PI decides whether to re-run with `--script`.
4. **After a successful add**, remind the PI (one line) that the claim-source map (`quality_reports/claim_source_map_{project}.md`) should reference the new `manuscript/<target>`; offer to update it if the map exists.
5. **`verify` output**: relay FAIL/WARN lines verbatim. For `MODIFIED`/`UNLEDGERED` never "fix" by editing the manuscript folder -- the remedy is always a `/promote` or `/promote revoke` decision by the PI. For `STALE`, offer to diff source vs promoted copy so the PI can decide whether to re-promote.

---

## Related

- Rule: `.claude/rules/explorations.md` (layout, ownership, invariants INV-18/23/24)
- Ledger: `manuscript/PROMOTIONS.md`
- Verifier check 3b and `/submit audit` run `promote.py verify --strict`
