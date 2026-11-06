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

## Review severity and coverage

Calibrate presentation to the stage: discovery reviews help explore feasibility, design reviews challenge assumptions, and execution/submission reviews demand supported claims and reproducibility. Use the selected rubric's deductions consistently. Never soften a factual, numerical, citation, or identification defect because a project is early, and never treat cautious language warranted by uncertainty as a defect.

The requested review scope controls coverage. A fatal finding blocks approval; it does not terminate the remaining independent checks in a comprehensive audit. Report what was inspected, recomputed, unavailable, and not applicable. Re-review fixes and affected dependencies; run a fresh complete review when the changes invalidate the previous scope.
