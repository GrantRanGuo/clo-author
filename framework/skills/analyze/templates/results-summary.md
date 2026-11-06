# Results Summary

Use for executed analysis. Omit sections that do not apply to the task and explain why; keep required but unexecuted specifications or reviews pending. Inspection and cleaning tasks can report their relevant data checks without an empty regression template. Every reported value must come from the linked output; never fill a blank with an invented result.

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

- [Any unexpected patterns, data quality issues, convergence problems]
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

Suggested command after specific authorization: `/promote explorations/[slug]/output/tables/[name].tex --script scripts/stata/04_estimation.do --reason "..."`
