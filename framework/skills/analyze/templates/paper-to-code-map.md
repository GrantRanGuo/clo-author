# Paper-to-Code Naming Map

**Purpose:** Map the notation and constructed concepts used by this analysis to code names and source definitions. Record the map for substantive analysis, keep it accessible from the setup script or data documentation, and reference it in `results_summary.md`. A data inspection without a manuscript needs only the relevant variable definitions.

---

## Template

Use a Markdown table or comment block in the relevant setup script, with the language's comment syntax. Fill only concepts used by the current analysis:

```text
# ============================================================
# Paper-to-Code Naming Map
# ============================================================
# Paper Symbol       | Code Name        | Description                | Source
# ----------------------------------------------------------------
# $Y_{it}$           | outcome          | [outcome variable]         | [dataset/column]
# $D_{it}$           | treatment        | [treatment indicator 0/1]  | [how constructed]
# $X_{it}$           | controls         | [control vector]           | [columns]
# $\alpha_i$         | fe_unit          | Unit fixed effect           | [absorbed]
# $\gamma_t$         | fe_time          | Time fixed effect           | [absorbed]
# $\hat{\beta}$      | beta_hat         | [main coefficient of interest] | [estimated]
# $ATT(g,t)$         | att_gt           | Group-time ATT             | [estimated]
# $G_i$              | group            | Treatment cohort year       | [constructed from]
# $\varepsilon_{it}$ | —                | Error term (not in code)    | —
# ============================================================
```

---

## Rules

1. **Cover every symbol in the equations implemented by this analysis.** Error terms can be marked "not in code." Unrelated equations do not block a scoped task.
2. **Code names use snake_case.** No camelCase, no dots-in-names.
3. **The Source column documents provenance.** Where does this variable come from? Raw data column? Constructed how?
4. **Match is exact.** If the paper calls it $D_{it}$, the code variable is `treatment` (or `treat` — pick one and stick with it). Never `treated`, `Treatment`, `is_treated`, and `treat` in different scripts.
5. **Establish the substantive mapping before implementation.** Maintain it when an authorized definition or naming change affects the scripts; do not silently change a variable's meaning.
6. **Include in results summary.** The writer agent reads this map to connect code output to paper claims.

---

## Design-Specific Extensions

### DiD / Event Study
| Paper Symbol | Code Name | Description |
|-------------|-----------|-------------|
| $G_i$ | `group` | Treatment cohort (year of first treatment) |
| $C$ | `never_treated` | Never-treated indicator |
| $ATT(g,t)$ | `att_gt` | Group-time average treatment effect |
| $\delta_e$ | `es_coef` | Event-study coefficient at relative time $e$ |

### IV
| Paper Symbol | Code Name | Description |
|-------------|-----------|-------------|
| $Z_i$ | `instrument` | Instrument variable |
| $\hat{D}_i$ | `d_hat` | Predicted treatment from first stage |
| $\beta_{2SLS}$ | `beta_2sls` | 2SLS estimate |
| $\beta_{RF}$ | `beta_rf` | Reduced-form estimate |

### RDD
| Paper Symbol | Code Name | Description |
|-------------|-----------|-------------|
| $X_i$ | `running_var` | Running variable |
| $c$ | `cutoff` | RDD cutoff value |
| $h$ | `bandwidth` | Bandwidth (MSE-optimal or CER-optimal) |
| $\tau_{RD}$ | `tau_rd` | RD treatment effect at cutoff |

### Structural
| Paper Symbol | Code Name | Description |
|-------------|-----------|-------------|
| $\theta$ | `theta` | Structural parameter vector |
| $u(\cdot)$ | `utility_fn` | Utility function |
| $\pi(\cdot)$ | `profit_fn` | Profit function |
| $m(\theta)$ | `model_moments` | Model-predicted moments |
| $\hat{m}$ | `data_moments` | Data moments |
