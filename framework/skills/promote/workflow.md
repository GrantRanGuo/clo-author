# Promote a Copy of a Result to the Manuscript

Follow the promotion gate in `framework/rules/explorations.md`. Producers and critics list Promotion Requests only for manuscript candidates. The PI explicitly authorizes the specific result and operation. The coordinating assistant executes that request through this skill. Neither a proposal, a score nor “looks good” grants promotion authority.

**Input:** `$ARGUMENTS` -- passed straight through to `scripts/promote.py`.

---

## Subcommands

| Command | Effect |
|---|---|
| `/promote <source> --reason "..." [--as <target>] [--script <path>]` | Copy `explorations/.../output/...` → `manuscript/tables|figures/...`, append an `active` ledger row with SHA-256 |
| `/promote <source> ... --force` | Replace an existing, different manuscript file (new row; previous stays in history) |
| `/promote correct <target> --source <source> --script <path> --reason "..."` | Append corrected attribution for an unchanged active result after specific PI authorization |
| `/promote revoke <target> [--reason "..."]` | Delete `manuscript/<target>`, append a `revoked` row |
| `/promote verify [--strict]` | Check ledger, target and source integrity plus producer location, existence and SHA-256. Strict mode also fails on warnings. |
| `/promote list` | Active promotions with source and short hash |

Paths above illustrate the defaults. `scripts/promote.py` reads project-owned `project-layout.json`; use `python3 scripts/project_layout.py show` to inspect the actual paths. `<target>` is relative to the configured manuscript directory (or may include that directory prefix). Logical `tables/` and `figures/` prefixes map to the configured result directories; their actual prefixes also work. Default targets use the configured tables directory for `.tex` and figures directory for images. The ledger stays at `<manuscript directory>/PROMOTIONS.md`. Do not relocate an existing ledger or promoted files by changing configuration; that requires a separately reviewed migration.

---

## Workflow

1. **Run the script exactly as asked** -- do not add `--force` unless the PI wrote it. If `--reason` is missing, ask for a one-line reason (it is recorded permanently); do not invent one.
   ```bash
   python3 scripts/promote.py add <source> --reason "<reason>" [--as ...] [--script ...]
   ```
2. **If the script refuses** (target exists and differs), show the refusal verbatim and ask whether to `--force`. Never delete or edit the manuscript file yourself.
3. **Missing or changed attribution.** Check the exploration log, inputs, script and result. Report the evidence and identify anything unresolved. For an unchanged target, execute `python3 scripts/promote.py correct <target> --source <source> --script <path> --reason "<reason>"` only when the PI specifically authorizes that correction. A retry of `add` cannot silently change attribution.
4. **After a successful add or replacement**, remind the PI that the claim-source map (`quality_reports/claim_source_map_{project}.md`) should reference the actual configured target path. Offer to update it if the map exists.

   For a result based on Stata estimates, include the Stata reminder from `framework/rules/explorations.md` §3, even when a wrapper produced the final exhibit. If the producer is unknown, phrase it conditionally. Skip known non-Stata results. Give the reminder once, adapting the command-line message to the actual status. For example, when both steps are pending, say

   > Keep the original do-file and evidence. Clean up a separate copy for replication, then request B1 (`tools stata-reproduce`) to check that the results are unchanged. B1 has not run.

   If a comparison exists, report its scope, verdict and evidence path for these versions. Flag any differences or gaps. This is a reminder only. Run B1 only on explicit request. Do not delay an authorized copy, rewrite code, change attribution or mark a match based on ledger verification.

5. **`verify` output**: relay FAIL/WARN lines verbatim. For `MODIFIED`/`UNLEDGERED` never "fix" by editing the manuscript folder -- the remedy is always a `/promote` or `/promote revoke` decision by the PI. For `STALE`, offer to diff source vs promoted copy so the PI can decide whether to re-promote.

---

## Related

- Rule: `framework/rules/explorations.md` (layout, ownership, invariants INV-18/23/24)
- Ledger: `manuscript/PROMOTIONS.md`
- Standard verification uses `promote.py verify`; submission audit uses `promote.py verify --strict`
