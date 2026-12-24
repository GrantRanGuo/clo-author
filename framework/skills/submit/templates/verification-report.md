# Recording a submission audit

Use the check IDs in `audit-10-checks.md`. Save only the filled block below as the original Markdown report, without fences, at `quality_reports/verification_report.md` or the agreed versioned path. Keep earlier reports intact. Use one row per check. Put detailed notes and logs in separate files and cite their paths in the table. Keep the reviewed revision identical across the report, scorecard and referee assignment.

```markdown
# Submission Verification Report

**Report version:** 1
**Mode:** submission
**Artifact / revision:** [exact revision]

| Check | State | Evidence | Reason |
|---|---|---|---|
| 1 | pending | | [Build and inspected output] |
| 2 | pending | | [Script execution] |
| 3 | pending | | [Integrity and promotion] |
| 4 | pending | | [Output freshness] |
| 5 | pending | | [Package inventory] |
| 6 | pending | | [Dependencies] |
| 7 | pending | | [Data provenance] |
| 8 | pending | | [Isolated replay and numerical comparisons] |
| 9 | pending | | [Output cross-reference] |
| 10 | pending | | [README] |
```

Replace each reminder with the actual outcome. Keep each row on one line. Escape a literal pipe as `\|`.

- `passed` requires evidence. State the evidence path and observation, including the command or runner and observed exit when applicable. Cite the detailed comparison for check 8. Put qualifications in Reason.
- `failed` requires the finding and its evidence. A failed required check blocks readiness.
- `pending` records what could not be checked and why. A missing input, declined command or unavailable tool leaves the affected check pending.
- `not_applicable` requires a substantive scope reason. Always verify the current submission artifact, integrity and freshness (1, 3, 4). Where Code or Data applies, execution and reproduction (2, 8) also apply. A theory paper without computation may justify excluding computational checks. A missing replication package for an empirical paper cannot justify exclusion.

From the project root, substitute the actual report and revision.

```sh
python3 -B -m framework.verification_report quality_reports/verification_report.md --revision 'manuscript/main.tex @ R17'
```

Add `--noncomputational` only for a theory-only paper with justified Code and Data exclusions. The submission checker derives applicability from the scorecard. Preserve the returned SHA-256, state and warnings. Only exit 0 with `MATCHED` establishes a structurally complete report for that revision. The command checks the report itself. A reviewer must inspect the logs, evidence and justifications independently.
