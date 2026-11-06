---
paths:
  - "quality_reports/pipeline_state.json"
  - "quality_reports/verification*"
---

# Lifecycle: Scoped Handoff Validation

Validate dependencies and outputs for the current task before a dependent step uses them. `permissions.md` is the dependency contract; `quality.md` defines required checks, status, and gates. This protocol does not add a new spec, plan, or phase approval.

## Before dispatch

1. Identify the role, task mode, ownership, requested artifact, and applicable dependencies. Apply inspection, preparation, estimation, writing, review, or submission prerequisites to that mode only.
2. Inspect required artifacts and the current evidence behind them. A matching filename, nonempty directory, expected heading, or journal score alone does not establish validity. Confirm the relevant definition, version, provenance, and required review.
3. If an input is missing, distinguish an optional aid from a required dependency. Use a justified default for optional inputs within the authorized scope. Keep missing required evidence pending and hold the step that depends on it; continue independent authorized work.
4. State any consequential research choice or changed scope that needs the PI's decision under `framework/CONTRACT.md`. Do not ask again for work already authorized or dispatch a dependent task with invented inputs.

For a read-only critic, provide the raw target, specification, applicable criteria, and reproducible inputs. Permit investigation and recomputation in an authorized temporary location while preserving production ownership. Follow the selected review mode: a blind audit excludes prior verdicts and producer self-assessments; a remediation check receives the relevant findings and repair evidence. Disclose any limits to independence or execution.

## After completion

Verify that the requested artifact exists, contains the required substantive content, and corresponds to the reported work. Compare its producing code, input/output versions, and execution evidence when relevant. Run affected checks before calculating the final gate. Compilation or rendering is required only for an affected document/output whose validity depends on it; a package-guidance edit does not need an unrelated manuscript build.

Obtain the applicable independent review before the dependent result or release advances. A producer's self-check does not satisfy it. Use the current report and artifact identity; do not accept a stale score for changed work. Missing required output or review remains pending, a demonstrated failure remains failed, and N/A requires a reason showing the requirement does not apply.

Record the outcome once in the active workflow's journal or state under `logging.md`. Route gaps to the responsible producer and recheck affected work. Preserve verified partial outputs and state exactly what remains incomplete.

## Failure and continuation

A blocking finding prevents approval of the affected artifact or dependent phase; it does not end a comprehensive audit or prohibit independent work. Complete every independently assessable applicable check when the user requested a full audit, including after a fatal finding. When a check cannot run, state the missing tool/input and keep the requirement pending rather than marking it passed or N/A.

Use the shared workflow's bounded remediation policy. Repeated failure or a consequential missing decision may need a focused PI response, but routine validation, logging, and review do not create additional approval loops.
