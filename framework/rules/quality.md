---
paths:
  - "quality_reports/**"
  - "manuscript/**"
---

# Quality: Evidence, Review States, and Readiness

This file is the single source for workflow thresholds, component weights, and aggregation. `permissions.md` owns role dependencies; specialist review rubrics own deductions. Quality readiness and user authorization are separate: no score permits an action the user or host has not authorized.

## Review states

Declare applicable components and checks from the task, paper type, and affected artifacts before aggregating. Each has one of these states:

| State | Meaning | Gate effect |
|---|---|---|
| `pending` | Required but unreviewed, incomplete, stale after relevant changes, or blocked by unavailable evidence/tools | Blocks the dependent gate; never exclude or renormalize it away |
| `passed` | All required applicable checks completed with current evidence, no unresolved blocking finding, and score at or above the relevant threshold where scored | Eligible for aggregation |
| `failed` | A required check failed, a blocking finding remains, or the scored component is below its threshold | Blocks the dependent gate regardless of the aggregate |
| `not_applicable` | Outside the declared task/paper scope, with a recorded substantive reason | Exclude and renormalize only this component |

Absence of a report, agent invocation, tool, result, or data access is not a reason for `not_applicable`. Uncertainty about applicability stays pending until resolved. A reviewer may report a provisional score for completed checks; a partial review is not a passing gate. A later relevant edit invalidates only the affected evidence and dependent checks.

## Thresholds

| Readiness gate | Requirement |
|---|---|
| Substantial research artifact / phase handoff | Applicable independent critic score at least **80**, all required checks completed, no unresolved blocking finding |
| Reviewed commit candidate | Applicable artifact reviews at least **80**, relevant verification passed |
| Reviewed PR candidate | Applicable artifact reviews at least **90**, relevant verification passed |
| Full research submission | Weighted overall at least **95**, every applicable scored component at least **80**, all required reviews and submission verification passed |

These are readiness gates for artifacts requiring research review, not requirements to manufacture a project score for a typo, documentation link, or other small maintenance fix. Complete task-appropriate checks for those fixes. Never label the producer's own checks as an independent critic score. Commit/PR readiness is reported only when relevant; the action still needs applicable authorization.

## Categorical strategy reviews

Strategist-critic reports use a categorical assessment. For a completed review, map its independent verdict transparently: `SOUND` → 100, `MINOR ISSUES` → 90, `MAJOR ISSUES` → 70, `CRITICAL ERRORS` → 0. Keep the original verdict and label the number as a policy mapping, not a separately measured score. A pending check prevents a completed passing assessment; a blocking finding cannot be averaged away. Other point-scored critics use their evidenced rubric scores.

## Full-project aggregation

Run required mechanical verification before evaluating final submission readiness. Do not require an overall score to dispatch the verifier: its report is an input to that score.

| Component | Independent score source | Weight | Applicability |
|---|---|---:|---|
| Literature | librarian-critic | 10 | Literature positioning in a research paper |
| Data | explorer-critic | 10 | Empirical data are used |
| Identification / strategy | strategist-critic | 25 | Research design, including descriptive measurement or structural strategy |
| Formal theory | theorist-critic | 20 | Formal results/identification theory are part of the paper, whether or not an agent was dispatched |
| Code | coder-critic | 15 | Computation or empirical construction supports claims |
| Domain review | domain-referee | 12.5 | Full manuscript submission |
| Methods review | methods-referee | 12.5 | Full manuscript submission |
| Manuscript | writer-critic | 10 | Full manuscript submission |
| Replication / verification | verifier | 5 | Full submission; scope adapted to the actual computational/noncomputational artifacts |

For applicable completed components compute `sum(weight * score) / sum(weight)`. Weights need not sum to 100 before normalization. Do not double-count data-engineer (covered by Code) or editor (synthesizes the two referee reports). Talk reviews are advisory to the paper's aggregate but still govern whether the requested talk is complete.

Verifier maps to 100 only when all required checks pass, 0 if a required check fails, and no final numeric score while checks are pending. A theory-only paper may justify Data and Code as not applicable; a missing dataset in an empirical paper cannot. List every component, status, evidence path, score if available, and reason for exclusions. If a required component is pending or failed, report the gate as blocked even when displaying a provisional aggregate.

## Checking referee evidence and readiness

For full submission, preserve prior scorecards and use a new version 2 readiness record. The verifier saves the original ten-check report using `framework/skills/submit/templates/verification-report.md`. Run its `framework.verification_report` command for the reviewed revision. Record the file's project-relative Markdown path in the Replication / verification row, reviewer `verifier`, actual verdict and the returned SHA-256 in the scorecard header. Standard commit and PR checks retain their scoped requirements and accept version 1 or 2.

The submission check reads the saved report, verifies its digest and revision, and requires all ten decisions with evidence or justified exclusions. A missing or incomplete report leaves the check pending, a changed report is stale, and a failed required check blocks readiness. Historical submission scores remain visible but cannot establish current readiness. Independently inspect supporting logs, reproduction, exclusions and component evidence. A matched report alone establishes none of those facts.

For full submission and any other readiness record that uses a referee, bind each applicable referee row to the original saved version 1 Markdown report. Use the readiness block in `templates/quality-report.md`. Match the paper title, paper type, review round, revision, reviewer role and recommendation. Record each report's SHA-256 from the checked `framework.referee_handoff` output. A missing save, unverified historical report, changed digest, conflicting assignment, incomplete checks or unresolved discrepancy cannot supply a passing score. Preserve previous records.

Use the exact calculated referee scores. Report the printed totals, any copied scores, the calculations and warnings. A correction within the same recommendation band that leaves all thresholds unchanged can be used immediately. A changed band, individual minimum or submission outcome in either direction requires reconciliation, even for rounding. Preserve known failures. For ambiguous inputs or consequential discrepancies, verify the original with the referee, retain any corrected report separately, check the handoff again and save a new scorecard. Never replace the recommendation or infer editorial approval.

After required verification, check the saved candidate from the project root. For example, for a first-round submission run

```sh
python3 -B -m framework.quality_gate quality_reports/quality_gate_2026-12-23.md --gate submission --revision 'manuscript/main.tex @ R17' --paper-type reduced-form
```

Use the actual file, current reviewed revision and assigned paper type. Add `--remediation` for that round. For a reviewed commit or PR use `--gate commit` or `--gate pr`. Only include referee inputs when applicable. Require exit 0 and `result` equal to `PASSED` for the requested gate. Report all warnings even on success. An absent check, command error, withheld score or other result prevents a readiness claim. Resolve stale evidence before rerunning. This check compares recorded identities and recalculates referee scores. Independently verify artifact currency, reviewer independence, coverage and the other evidence files. A saved page or prior pass cannot establish current readiness.

## Review severity and coverage

Calibrate presentation to the stage: discovery reviews help explore feasibility, design reviews challenge assumptions, and execution/submission reviews demand supported claims and reproducibility. Use the selected rubric's deductions consistently. Never soften a factual, numerical, citation, or identification defect because a project is early, and never treat cautious language warranted by uncertainty as a defect.

The requested review scope controls coverage. A fatal finding blocks approval; it does not terminate the remaining independent checks in a comprehensive audit. Report what was inspected, recomputed, unavailable, and not applicable. Re-review fixes and affected dependencies; run a fresh complete review when the changes invalidate the previous scope.
