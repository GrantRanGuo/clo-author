# Analyze

Inspect data, implement a specified cleaning task, or run an analysis pipeline. Use the **Data-engineer** for preparation and figures, the **Coder** for estimation, and **coder-critic** for independent review of substantive analysis artifacts. Resolve roles and execution tools through the active host adapter.

**Input:** `$ARGUMENTS` — dataset path, analysis goal, or existing specification; optional `--dual language1,language2` for an independent cross-language implementation.

## 1. Establish the task and inputs

Follow the authorization policy in `framework/CONTRACT.md`, dependencies in `framework/rules/permissions.md`, and review requirements in `framework/rules/quality.md`. An existing approved task does not need another spec, plan, or phase approval.

| Requested work | Inputs needed |
|---|---|
| Inspect files, dimensions, missingness, or merge feasibility | Accessible data and the requested inspection; no strategy memo or estimator prerequisite |
| Clean or construct variables to an established definition | Source provenance, construction and sample definitions, expected outputs |
| Implement a substantive analysis | The applicable reviewed strategy or sufficiently explicit user specification, required data, estimand, sample, estimator, and inference choices |
| Recompute or repair an existing result | The original specification, relevant scripts and inputs, and the requested verification or change |

Read relevant project facts, source documentation, and only the coding standards for languages used. For a substantive analysis, record the specification, naming map, outputs, assumptions, and unresolved dependencies using `templates/pre-code-report.md`; a concise section in the plan or results summary is enough. For a bounded inspection or small repair, record only information needed to reproduce that task.

If a missing choice changes the estimand, sample, variable meaning, identification, or inference, surface that choice before dependent implementation. Continue independent authorized inspection or preparation. A missing memo alone does not invalidate a sufficiently explicit user specification; cite what actually defines the task. If required data or execution tools are unavailable, report the dependent step as pending and preserve any verified partial work.

## 2. Prepare data when needed

Dispatch the Data-engineer only for the requested preparation scope. Use Python by default, under `framework/rules/language-policy.md`.

- Preserve existing raw inputs and the data mirror; use the registered ingestion path for new sources.
- Document source identifiers, units, timing, missingness, merge cardinality and match rates, and every sample exclusion with counts. Missing or unmatched data is not an observed zero.
- Construct variables to the agreed definitions. Save reusable cleaned datasets in `data/cleaned/`, codebooks in `data/docs/`, and computed summaries or figures in the exploration output directory.
- Validate schema, keys, joins, ranges, and handoff formats relevant to the task. Produce a table or figure only when it serves the request or the analysis plan.

## 3. Implement and run the specified analysis

For every new Stata estimation do-file, apply **B1 readiness** in `framework/references/coding-standards-stata.md` from the first run. Adapt `templates/stata-script-structure.do` to save the attempt log, each successful fit's `.ster` and live `e(sample)` keys, and the ordered mapping to exported results. Check the files and report gaps. Run the paired B1 comparison only on explicit request.

For substantive estimates, follow `references/specification-history.md`. Wire `scripts/spec_history.py` or an equivalent existing record into the driver before estimation. Capture every attempt, including unreported or null results, failed fits, later additions and retries. Separate the specification, execution outcome and reporting decision. Keep legacy coverage limits explicit. Inspection or cleaning alone needs no estimation history.

The Coder implements the agreed main specification and required diagnostics and robustness checks. Preserve the Python-preparation/Stata-estimation policy; discover the actual available Stata runner rather than assuming a tool name is callable. R is supplemental; Julia requires a user request. Document justified deviations under the language policy.

Save numbered scripts under `scripts/{python,stata,R}/`, with numbering indicating run order. Use `scripts/julia/` only when requested. Persist the data, fitted estimates, and intermediate objects needed for reproduction and downstream use in suitable formats: for example parquet/CSV or `.dta` for data, `.ster` and logs for Stata estimates, `.rds` for R objects, and portable result tables. Do not force all languages through R serialization or save every temporary variable.

All computed tables, figures, objects, and execution logs go to `explorations/<slug>/output/`, honoring the project's output organization. Table exports are bare `tabular`; figure captions live in the manuscript. Load `framework/rules/content-standards.md` when producing these artifacts. Reusable cleaned data and its documentation follow the preparation locations above.

For an analysis that produces estimates, write `explorations/<slug>/results_summary.md` with actual estimates, standard errors or other applicable uncertainty measures, sample sizes, diagnostics, required robustness results, source/output paths, and execution status. Include all reported specifications or link to their complete machine-readable results. Label unexecuted work as pending; do not invent results. A data inspection or cleaning task instead needs its relevant diagnostics and reproducibility record, not an empty regression-results template.

Include **Result Sanity Checks** from `templates/results-summary.md` in every substantive results summary. Flag unexpected signs, magnitudes, significance or lack of significance, and material sensitivity across specifications against a justified benchmark. The Coder investigates each warning from data preparation through inference and records the evidence beside the results.

## 4. Verify and review the artifact

For estimation, reconcile the plan's required IDs, independently logged attempts and run history. Link them from the summary and account for every committed check. Have the critic check omissions, failures, changes after seeing outcomes, evidence and reporting decisions against the actual scripts, logs and results. Identify comparisons that change the estimand. Keep missing required checks pending.

Run task-appropriate execution and output checks before final evaluation. Dispatch coder-critic for substantive analysis or cleaning artifacts and for an explicitly requested independent audit, as defined in `quality.md`. Do not reproduce the critic's checklist or scores here. Supply the task/specification and reproducible inputs; the critic may recompute in an authorized temporary location without editing production sources.

Save the report to `quality_reports/[artifact]_code_review.md`. Use the review mode requested: comprehensive audits finish every independent applicable check; remediation reviews verify specified repairs and relevant regressions. Missing required evidence or review remains pending and blocks the dependent gate, rather than becoming N/A. A fatal finding blocks approval while other independent checks continue.

For substantive results, have coder-critic independently check for missed warnings and verify each investigation. The Coder updates the summary from the review report. Address findings through the responsible producer, rerun affected analyses and checks, and obtain fresh review. Follow the bounded revision policy in the shared workflow. Generate an HTML report or refresh the dashboard only when requested or when those artifacts are part of the active deliverable.

## 5. Report results and remaining decisions

Provide the verified finding, scripts and output paths, review status, and any unresolved dependency. Carry open material warnings into the user-facing report beside each affected finding. State what remains uncertain and what would resolve it. Distinguish a producer's checks from independent review. Include a Promotion Request table only for manuscript candidates: candidate path, proposed manuscript target, producing script, and reason. Promotion requires the PI's explicit authorization of the specific result and the ledger/hash procedure in `framework/rules/explorations.md`; an analysis request or passing review does not grant it.

## Cross-language mode

`--dual language1,language2` requests two implementations of the same specification. Prepare one documented input dataset, give each Coder the same specification, and keep implementation work independent. The requested language pair authorizes those languages for this comparison; record the primary result under the language policy. Each implementation receives the required review before its results are used.

Use `config/replication-tolerances.json` unless the project or design supplies a justified tolerance. Record the chosen tolerances before comparing results. Compare sample membership and sizes, estimates, standard errors, and p-values, including inference and small-sample corrections. Near-zero quantities need absolute as well as relative tolerance; flag significance-boundary disagreements without declaring either implementation correct.

Save exact values, differences, specifications, and unresolved discrepancies to `quality_reports/cross_language_comparison.md`. Investigate divergences through sample selection, coding, defaults, optimizer convergence, and variance corrections. Agreement is corroboration, not proof: implementations can share the same data or specification error. A material unexplained discrepancy leaves the affected result pending and may require a research decision.

## Resources to load when applicable

| Resource | Use |
|---|---|
| `framework/skills/analyze/templates/pre-code-report.md` | Record inputs and decisions for substantive analysis |
| `framework/skills/analyze/templates/paper-to-code-map.md` | Map notation and constructed variables across scripts |
| `framework/skills/analyze/templates/python-script-structure.py` | Python preparation or analysis scaffold |
| `framework/skills/analyze/templates/stata-script-structure.do` | Stata estimation scaffold |
| `framework/skills/analyze/templates/r-script-structure.R` | Supplemental R scaffold |
| `framework/skills/analyze/templates/results-summary.md` | Executed analysis handoff |
| `framework/skills/analyze/references/specification-history.md` | Record attempts and reconcile planned and executed estimates |
| `framework/skills/analyze/references/table-standards.md` | Table formatting and examples |
| `framework/skills/analyze/references/figure-standards.md` | Figure formatting and examples |
| `framework/skills/analyze/config/replication-tolerances.json` | Cross-language numerical tolerances |
| `framework/skills/analyze/gotchas.md` | Relevant data, execution, or language pitfalls |
