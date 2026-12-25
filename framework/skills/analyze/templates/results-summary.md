# Results Summary

Use for executed analysis. Keep **Result Sanity Checks** in every substantive results summary. Explain any other omissions and mark required but unexecuted specifications or reviews pending. Inspection and cleaning tasks can report their relevant data checks without an empty regression template. Link every reported value to its output. Never invent a missing result.

**Project:** [project name]
**Date:** [YYYY-MM-DD]
**Scripts:** [list scripts that produced these results]
**Specification:** [memo/user specification and version]
**Execution:** [run command or runner, date, input and output paths, log]
**Review:** [required review status and current report; separate producer checks]

---

## Paper-to-Code Naming Map

| Paper Symbol | Code Name | Description |
|-------------|-----------|-------------|
| $Y_{it}$ | [name] | [outcome] |
| $D_{it}$ | [name] | [treatment] |
| $\hat{\beta}$ | [name] | [main coefficient] |

---

## Key Findings

| Result | Estimate | SE | 95% CI | p-value | N | Table/Figure |
|--------|----------|-----|--------|---------|---|-------------|
| Main effect | | | | | | Table X |
| [Heterogeneity 1] | | | | | | Table Y |
| [Heterogeneity 2] | | | | | | Table Y |

### Interpretation
- [One sentence: magnitude and direction of main effect]
- [One sentence: economic significance — what does the coefficient mean in real terms?]
- [One sentence: comparison to prior literature if available]

---

## Result Sanity Checks

Compare each substantive finding with a justified benchmark from economic reasoning, an accounting identity, the design, comparable research or a verified prior run. Check that units, populations and estimands are comparable. If no credible benchmark exists, say so and check construction and inference directly.

Compare estimates and uncertainty together. Across different specifications, crossing a significance cutoff alone does not warrant a warning. For cross-language replication of the same specification, still flag disagreements at significance thresholds under `framework/skills/analyze/config/replication-tolerances.json`.

Place **WARNING [ID]** beside each affected finding while the concern is open. Record the following once per warning. If none arose, summarize the checks performed and link the evidence. Identify any pending checks separately.

- **[ID] · [status]** — [specification, observed result and uncertainty, benchmark and source, why the difference matters]
- **Coder investigation** — [trace from source through cleaning to estimation, checks run, findings and exact script, log or output references]
- **Independent review** — [coder-critic report and evidence for this run, or pending]
- **Disposition** — [implication for the finding, remaining question or action, and any correction and rerun references]

Use the relevant checks below. Preserve the specified analysis and all findings. Never choose a sample, transformation or specification to recover a preferred sign or significance level.

| Unexpected pattern | What to investigate |
|---|---|
| Unexpected sign | Variable direction, treatment coding, reference group, join keys, timing and sample selection |
| Unusually large or small magnitude | Units, scaling, denominators, duplicate rows, outliers and winsorization |
| Unexpected statistical significance or unusually narrow interval | Merge cardinality, repeated observations, sample changes, clustering and standard error calculation |
| Unexpected lack or loss of significance | Measurement error, missingness, restrictive filters, remaining identifying variation and precision relative to the effect of interest |
| Sensitivity across specifications | Changes in sample membership, construction, estimand or inference and the influence of individual observations. Compare on a common sample when appropriate |

These statuses describe the investigation. Review states follow `framework/rules/quality.md`.

| Status | Action |
|---|---|
| Warning raised | The Coder investigates and records evidence. Keep independent verification pending until reviewed. |
| Investigated and verified | Cite the independent check and retain the result, even when its economic explanation remains open. |
| Error confirmed | Mark the affected check failed. The authorized producer corrects the cause, reruns affected analyses and obtains fresh review. Retain the warning, mark the original result superseded and link the corrected result. |
| Unresolved | Record the missing evidence or remaining concern and the next check. Keep affected verification pending for material concerns or incomplete required checks. |

---

## Specification history

Link the run history, specification plan and independent dispatch log once. Give the reconciliation result and scope. Cite run IDs for reported estimates. Account for missing, failed, interrupted, superseded and excluded attempts, including nulls. Identify which choices followed outcome inspection and why they changed. Separate different estimands and summarize sensitivity within each group. Preserve earlier results and note incomplete historical coverage. See `framework/skills/analyze/references/specification-history.md`.

For new Stata estimates, link the ordered model-to-output map and give the paths or naming patterns for each attempt log, `.ster` and sample file. Name the key fields and record the membership checks and any gaps. Report a paired B1 verdict only if requested and actually checked.

## Robustness

| Check | Result | Consistent with main? | Table/Figure |
|-------|--------|-----------------------|-------------|
| [Alternative controls] | | Yes / No / Partially | Table R1 |
| [Alternative sample] | | Yes / No / Partially | Table R1 |
| [Placebo test] | | Pass / Fail | Table R2 |
| [Alternative estimator] | | Yes / No / Partially | Table R3 |

### Robustness Assessment
- [One sentence: overall robustness pattern]
- [Flag any specification where results change materially]

---

## Descriptive Statistics

| Variable | N | Mean | SD | Min | Max |
|----------|---|------|----|-----|-----|
| [Outcome] | | | | | |
| [Treatment] | | | | | |
| [Key control 1] | | | | | |

---

## Data Notes

- **Sample size:** [N observations, N units, T periods]
- **Period:** [start year -- end year]
- **Key exclusions:** [list sample restrictions and how many observations each drops]
- **Missing data:** [how handled — dropped / imputed / indicator]
- **Merge rates:** [if applicable — N matched / N total]

---

## Flags and Anomalies

- [Other data quality or convergence issues. Refer to warning IDs for issues already recorded above.]
- [Any results that the writer should caveat or investigate further]
- [Any deviations from the strategy memo and why]

---

## Output Files

### Tables
| File | Description | Intended paper location |
|------|-------------|------------------------|
| `explorations/[slug]/output/tables/[name].tex` | [what it shows] | Table [N] |

### Figures
| File | Description | Intended paper location |
|------|-------------|------------------------|
| `explorations/[slug]/output/figures/[name].pdf` | [what it shows] | Figure [N] |

### Intermediate Objects
| File | Description |
|------|-------------|
| `explorations/[slug]/output/objects/[name].[format]` | [what it contains; e.g. .ster, .parquet, .csv, or .rds] |

---

## Promotion Request

Include this section only for manuscript candidates. Each result needs the PI's specific authorization and the ledger/hash procedure in `framework/rules/explorations.md` (INV-24). Passing formatting or independent review does not itself grant promotion permission.

| Candidate (under `output/`) | Proposed target (`manuscript/`) | Producing script | Why it belongs in the paper |
|-----------------------------|----------------------------------|------------------|-----------------------------|
| `tables/[name].tex` | `tables/[name].tex` | `scripts/stata/04_estimation.do` | [main specification / headline result] |
| `figures/[name].pdf` | `figures/[name].pdf` | `scripts/R/06_figures.R` | [...] |

For Stata estimates, remind the PI to preserve the original, clean up a separate replication copy and request B1 to verify unchanged results. Record or link the note from `framework/rules/explorations.md` §3 with the two paths, pending work, B1 status and any report. Run B1 only on explicit request.

Suggested command after specific authorization: `/promote explorations/[slug]/output/tables/[name].tex --script scripts/stata/04_estimation.do --reason "..."`
