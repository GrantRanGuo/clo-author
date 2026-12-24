# Robustness Plan Template

Identify the project, claim, design and date. Rank threats by consequence. Select relevant checks and specify the sample, estimator, comparison, uncertainty measure and decision criteria before inspecting results. Label later additions. Implement and report every committed check, including results that weaken a claim. Keep unavailable checks pending with the reason.

| Threat | Example check | What to report and how to respond |
|---|---|---|
| Measurement and coverage | Vary defensible link rules and denominators | Report matches, duplicates, missingness and bounds. Limit inference to the covered population if generalization is unsupported. |
| Anticipation or divergent paths | Inspect timing and estimable leads. Vary plausible trend deviations. | Show intervals, joint uncertainty, support and sensitivity of the target effect. Explain which departures matter. |
| Weak instruments or direct channels | Assess rank and strength. Examine a justified negative control. | Report weak-identification-robust sets and institutional evidence on exclusion. State when the effect remains unidentified. |
| Sparse or manipulated assignment scores | Audit support, heaping, sorting and feasible windows. | Quantify extrapolation assumptions and the sensitivity of the local contrast. |
| Sensitivity to specification or sample | Vary justified controls, cohorts, estimators or windows | Reconcile units, estimands, weights and sample composition before comparing estimates. Report all prespecified variants. |
| Dependence and multiplicity | Compare defensible covariance models and apply the planned error criterion to the stated family | Compare intervals and adjusted inference. Explain changes in precision and conclusions. |
| Falsification | Prespecify why a placebo outcome, population or date should be unaffected | Define a consequential departure in the outcome's units. Report the estimate, interval, power and possible contamination. If the interval permits large violations, the check remains inconclusive even with a large p-value. |
| Structural or theoretical assumptions | Vary functional form, calibrated inputs or equilibrium selection. Compare untargeted moments or distinguishing predictions. | Report the ranges supported by the data, where predictions diverge and what changes the counterfactual conclusion. |

A change in sign or significance can be informative. Evaluate the implementation and interpretation against the plan. Never select a specification because it preserves a preferred result.
