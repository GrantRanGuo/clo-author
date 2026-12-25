# Code Review: 16 Check Categories

Used by the coder-critic agent for code review. Apply `../references/review-contract.md` and `framework/rules/language-policy.md`; load `../references/r-code-checks.md` only for R files. Check the actual language and consumers of each output.

---

## Prerequisite Checks

**Before running categories:**

- Read `framework/rules/content-invariants.md` -- enforce INV-13 through INV-19. Cite invariant numbers (e.g., "violates INV-16") in report alongside deductions.
- Identify the paper type (reduced-form, structural, theory+empirics, descriptive) from the strategy memo or the code itself. This determines which checks apply.

---

## Strategic Alignment (Categories 1-4)

### 1. Code-Strategy Alignment
- Does the code implement EXACTLY what the strategy memo specifies?
- Same estimator? Same fixed effects? Same clustering? Same sample restrictions?
- Any silent deviations?
- For substantive estimation, compare the required specifications and actual dispatches with the attempt history and summary. Check unreported nulls, failures, superseded runs, changed estimands, post-outcome choices and explanations for exclusions. Verify logs and results independently. Use `framework/skills/analyze/references/specification-history.md` and report any gaps in coverage.

### 2. Paper-to-Code Naming Map
- Does a naming map exist in the project setup, specification, or `results_summary.md`?
- Do code variable names map to the paper notation consistently?
- Are all key parameters traceable from paper equation to code variable?

### 3. Sanity Checks

Compare the results with justified benchmarks independently of the Coder's explanation. Where no credible benchmark exists, check construction and inference directly. Reconcile your findings with **Result Sanity Checks** in `results_summary.md`. Report missed warnings and trace each concern through source definitions, cleaning, estimation and inference. Recompute a contrasting case when feasible. A verified sign reversal relative to a prior paper may reflect different populations. A reversed treatment code is a defect.

For each warning, cite the evidence, disposition and affected check in your report. Verify corrections against the rerun, including dependent outputs. Material unresolved concerns and missing required evidence leave the affected verification pending. Continue unrelated checks.

**Reduced-form:**
- Verify treatment coding, reference category, units, transformations and sample counts against inputs.
- Compare estimates and intervals with relevant benchmarks on commensurate scales.
- For event studies, separate the omitted reference from estimable leads and check cohort support.
- For IV, inspect relevance, rank and weak-identification diagnostics for the specification and dependence structure.

**Structural:**
- **Parameter values:** Are estimated parameters in plausible ranges from the literature?
- **Model fit:** Does the model reproduce data moments not used in estimation?
- **Convergence:** Did the optimizer converge? Multiple starting values tried?
- **Counterfactual magnitudes:** Are simulated policy effects plausible?

**Theory + empirics:**
- **Test results coherent?** Do findings tell a consistent story across predictions?
- **Effect magnitudes:** Are they consistent with what the model predicts?

**Descriptive:**
- **Magnitudes meaningful?** Are documented patterns large enough to matter?
- **Construction choices defensible?** Would alternatives change the key facts?

### 4. Robustness
- Did the Coder implement ALL robustness checks from the strategy memo?
- Explain which changes alter the estimand, sample, estimate or uncertainty. Check that the report discloses sensitivity and all prespecified results.
- For a placebo, compare the interval with substantively important departures from the intended null. A noisy estimate may leave large effects unresolved.

---

## Code Quality (Categories 5-16)

### 5. Project Layout
- Is execution order documented and reproducible across the languages used?
- Does the declared entrypoint orchestrate the required scripts without manual hidden steps?
- Are reusable functions and project paths organized consistently with the existing project?

### 6. Script Headers
- Are purpose, inputs, outputs, and relevant paper/specification references clear?
- Are dependencies and execution order discoverable without reading unrelated scripts?

### 7. Console Output Hygiene
- Do logs expose meaningful progress, warnings, and errors without decorative or debugging noise?
- Are output summaries and failure diagnostics retained where the pipeline expects them?
- Use the actual language's logging conventions; R-specific calls belong in the R checklist.

### 8. Reproducibility
- Are dependency versions, input provenance, and configuration recorded sufficiently to rerun?
- Are paths portable and output directories created before use?
- Does stochastic work declare seeds and handle parallel random streams correctly? Deterministic scripts need no seed.
- Does the pipeline preserve existing raw inputs and distinguish missing values from observed zero?

### 9. Numerical Discipline
**This category is critical.**
- **Float comparison:** Use a justified tolerance for approximate quantities; do not flag exact discrete/sentinel comparisons merely for using equality.
- **Domains:** Check probability ranges and inverse-link/log domains. Correct numerical roundoff only when justified; do not clamp away a material computational error.
- **Allocation:** Avoid repeated copying/growing objects where it materially harms this language's runtime; ordinary Python list append is not an R allocation anti-pattern.
- **Finite values:** Detect unexpected missing, NaN, or infinite results after numerical operations; distinguish expected missingness explicitly.
- **Stability:** Check denominators, scaling, matrix conditioning, and convergence where the computation requires them.

### 10. Function Design
- Are nontrivial inputs, outputs, assumptions, and consequential preconditions documented and checked?
- Do names and return values communicate meaning without hidden global side effects?
- Are constants/configuration explicit and reusable functions scoped to the actual task?
- Use language-appropriate conventions rather than requiring Roxygen or R list returns universally.

### 11. Figure Quality
- Consistent palette, readable labels and dimensions, and appropriate publication fonts
- No internal title duplicating the manuscript caption
- Explicit export format and dimensions; no opaque background hiding plotted content
- Inspect the rendered figure, not only its plotting code

### 12. Table Quality
- Bare `tabular` output for manuscript consumers, without a duplicate `table` wrapper
- Booktabs rules and human-readable labels
- Significance conventions match the project; notes identify standard errors, units, and sample
- Values agree with the underlying approved estimates and exports

### 13. Intermediate Outputs and Checkpoints
- Persist the intermediate data, estimates, and metadata required by actual downstream consumers
- Use the declared format (for example Parquet/CSV, Stata data/estimates, or RDS for an R consumer)
- Preserve provenance and deterministic output paths; avoid regenerating an estimate solely to style a figure
- Missing required output is a substantive defect; every temporary computed object does not need serialization

### 14. Comment Quality
- Comments explain consequential choices and reference implemented equations where useful
- No misleading stale comments or dead code
- For Stata, read the do-file as a coauthor. Can you explain the observation unit, variable construction and units, eligibility and the reason for each material change between models? Cite the lines where an unexplained choice, misleading name or chain of macros obscures the comparison. Allow concise loops for repeated work.

### 15. Error Handling
- Reject invalid inputs with informative diagnostics
- Do not silently replace computation failures with a valid-looking zero, missing value, or partial result
- Count and report failed simulation/bootstrap replications
- Clean up temporary resources and parallel workers on failure as well as success

### 16. Language-Specific Risks
- **Python preparation:** Validate merge cardinality and match rates, dtypes/missingness, grouping and index alignment, and file exports for the Stata consumer.
- **Stata estimation:** Check sample/weights, estimator and clustering options, saved results/logs, and return-code handling. Broad `capture` must not hide a failed estimation.
- **B1 readiness for new Stata estimation do-files.** Trace every attempt to its ID, log and return code. For each successful fit, verify a distinct `.ster`, keys saved from live `e(sample)` before the next fit or reload, unique complete keys, retained count against `e(N)` and an ordered mapping to the actual exports. Check unreported fits too. Flag missing or unsupported evidence as incomplete. For unexecuted code, review the capture steps and leave runtime verification pending. Run the paired B1 comparison only on explicit request.
- **Stata columns.** Trace each relevant column to the named fit and export. Identify changes in controls, fixed effects, weights, sample rules and inference. Verify the output order, labels and units against the actual models. Distinguish eligibility from realized membership using live `e(sample)` or saved observation keys. Matching counts alone leave membership unverified.
- **Stata refactors.** Apply `framework/references/coding-standards-stata.md`. Compare sample keys, estimates, uncertainty and downstream outputs from the same inputs and entry point before and after the edit. Mark missing comparisons pending. Use the existing rubric once per evidenced defect. Style preferences alone carry no deduction.
- **R supplement:** Read `../references/r-code-checks.md` only for R files.
- **Julia:** Only when requested; validate types, mutation, RNG use, allocation, and numerical domains in the actual implementation.
- Verify unfamiliar library/package behavior from its documentation rather than inventing an API or penalizing a valid alternative.

---

## Data Cleaning (Stage 0)

- Merge rates documented? (< 80% = flag)
- Sample drops explained with counts?
- Missing data handling documented?
- Variable construction matches strategy memo definitions?

---

## Paper-Type-Specific Checks

### Structural Code
- Optimization uses multiple starting values?
- Convergence reported (gradient norm, iterations, exit code)?
- Log-likelihood / moment function returns correct dimensions?
- Counterfactual simulation re-solves the model (not just changing one variable)?
- Welfare computation documented and correct?
- Parameter standard errors computed correctly for the estimation method?

### Simulation / Monte Carlo Code
- DGP function is standalone (takes seed, returns data)?
- Seeds pre-generated and documented?
- Simulation parameters defined as named constants, not scattered?
- Coverage, bias, RMSE computed and reported correctly?
- Parallel random streams controlled appropriately for the language/runtime?

---

## Standalone Mode

For standalone `/review --code`, run applicable categories **5-16**. Include categories **1-4** when the request or pipeline includes strategy/estimand alignment. Report required but unavailable evidence as pending; do not label the narrower review a full research validation.

---

## Report Format

```markdown
# Code Audit -- [Project Name]
**Date:** [YYYY-MM-DD]
**Reviewer:** [actual reviewer and role]
**Artifact / revision:** [source path and revision]
**Score status:** [final / provisional]
**Paper type:** [Reduced-form / Structural / Theory+Empirics / Descriptive]
**Score:** [XX/100, or provisional if required checks are pending]
**Scope:** [Research alignment + code / Standalone code]
**Review mode:** [Comprehensive / Quick triage / Remediation]
**Evidence:** [Static inspection / Executed checks, commands and output paths]
**Pending or N/A:** [Required check and dependency / Inapplicable check and reason]

## Code-Strategy Alignment: [MATCH/DEVIATION]
## Paper-to-Code Map: [PRESENT/MISSING]
## Sanity Checks: [PASS/CONCERNS/FAIL/PENDING/N/A]
[Warning ID or newly identified concern, independent checks and evidence, disposition, effect on verification and any remaining action. If none, summarize coverage or explain why outside scope.]
## Numerical Discipline: [PASS/CONCERNS/FAIL]
## Robustness: [Complete/Incomplete]

## Code Quality (12 categories)
| Category | Status | Issues |
|----------|--------|--------|
| Project layout | passed/failed/pending/N/A | [details] |
| Script headers | passed/failed/pending/N/A | [details] |
| Console output | passed/failed/pending/N/A | [details] |
| Reproducibility | passed/failed/pending/N/A | [details] |
| Numerical discipline | passed/failed/pending/N/A | [details] |
| Function design | passed/failed/pending/N/A | [details] |
| Figure quality | passed/failed/pending/N/A | [details] |
| Table quality | passed/failed/pending/N/A | [details] |
| Intermediate outputs | passed/failed/pending/N/A | [details] |
| Comment quality | passed/failed/pending/N/A | [details] |
| Error handling | passed/failed/pending/N/A | [details] |
| Prohibited patterns | passed/failed/pending/N/A | [details] |

## Score Breakdown
- Starting: 100
- [Deductions]
- [Outstanding checks and effect on readiness]

## Completion and Escalation
[Required pending checks, blocking findings, and routing under permissions.md; gate calculation under quality.md]
```
