# Design Checklist: Regression Discontinuity Design

## Setup
- [ ] **Running variable:** [name and definition]
- [ ] **Cutoff:** [value and institutional basis]
- [ ] **Sharp or fuzzy?** Sharp: treatment jumps from 0 to 1 at cutoff. Fuzzy: treatment probability jumps.
- [ ] **Is the cutoff known to agents?** If so, manipulation is a concern.

## Support and Bandwidth Selection
- [ ] Verify the assignment variable's original precision, rounding, heaping and tie rule. Plot frequencies and report distinct values, observations and the nearest support points on each side in each window.
- [ ] For a sufficiently dense score, document bandwidth selection, local polynomial order, effective sample and bias control. For sparse support, explain the extrapolation from observed values to the cutoff. Justify smoothness restrictions, bounds or a credible local randomization window before estimating. If these cannot be defended, describe the observed contrast and leave causal identification open.

## Manipulation Testing
- [ ] Investigate incentives and ability to sort. Apply a continuous density test only when its assumptions fit the recorded score. For coarse scores, inspect mass points, institutional rules and potential sorting within bins.

## Covariate Balance at Cutoff
- [ ] Run RDD with each pre-determined covariate as the outcome
- [ ] Report magnitudes, intervals and multiplicity. Investigate material imbalance and potential sorting. Covariate adjustment alone cannot establish continuity.

## Estimation and Inference
- [ ] State the local estimand and justify continuity of relevant potential outcomes or the assignment mechanism for a local experiment. Plot supported observations and fitted contrasts.
- [ ] For fuzzy designs, report the outcome and treatment jumps and their ratio when identified. Justify exclusion and monotonicity for a local complier interpretation. Assess weak first stages and use appropriate inference.
- [ ] Match bias control and uncertainty to the design. For example, justify robust bias-corrected local polynomial intervals with adequate support. For sparse scores, quantify sensitivity to interpolation or extrapolation.
- [ ] Justify clustering from assignment, sampling or shared shocks. Repeated values such as age in years alone give no such justification. Clustering by score cannot generally correct approximation bias. See [Kolesár and Rothe](https://www.aeaweb.org/articles?id=10.1257/aer.20160945).

## Robustness Checks
- [ ] **Alternative bandwidths:** 0.5x, 0.75x, 1.25x, 1.5x of optimal
- [ ] **Donut hole:** exclude observations very close to cutoff (e.g., within 1 unit)
- [ ] **Polynomial order:** linear vs. quadratic
- [ ] **Placebo cutoffs** — choose windows free of actual assignment changes. Justify the null and report estimates, intervals and power to detect meaningful discontinuities.
- [ ] **Covariate inclusion** — explain changes in support, precision and estimates.
- [ ] **Alternative kernel:** triangular (default), uniform, Epanechnikov
- [ ] **Sensitivity to running variable measurement** (if discrete or coarsened)

## Common Pitfalls
- Excluding ties or a neighborhood can change the population and increase extrapolation. Justify any exclusion relative to the actual assignment rule.
- A coarsened proxy may misclassify which side of the true threshold a unit occupies. Recover the actual input or bound the implications of ambiguity.
