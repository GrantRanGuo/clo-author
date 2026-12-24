# Design Checklist: Event Study

## Setup
- [ ] **Event definition:** What constitutes the event? When does it occur?
- [ ] **Treatment timing:** Is there a single event date or staggered adoption?
- [ ] **Leads/lags:** How many pre-treatment and post-treatment periods?
- [ ] **Reference period:** Which period is normalized to zero? (Typically t=-1)

## Specification

For a common adoption date among treated units and a never-treated comparison group, set every event indicator to zero for the comparison group. With an untreated baseline at −1, the specification is
$$
Y_{it} = \alpha_i + \gamma_t + \sum_{e \neq -1} \delta_e \cdot \mathbf{1}[t - G_i = e] + X_{it}'\beta + \varepsilon_{it}
$$

- [ ] Unit fixed effects ($\alpha_i$)
- [ ] Time fixed effects ($\gamma_t$)
- [ ] Relative time indicators ($e$): leads and lags
- [ ] Reference period omitted (e.g., $e = -1$)
- [ ] Controls ($X_{it}$) if any

## Staggered Treatment

If treatment timing varies across units, a heterogeneity-robust estimator is required:

| Estimator | Approach | R Package |
|-----------|----------|-----------|
| Callaway-Sant'Anna (2021) | Group-time ATT, aggregate to event time | `did::att_gt()` + `aggte(type = "dynamic")` |
| Sun-Abraham (2021) | Interaction-weighted | `fixest::sunab()` |
| Borusyak-Jaravel-Spiess (2024) | Imputation | `didimputation` |

A pooled two-way fixed-effects event study with staggered adoption can mix different event times and contaminate leads when effects differ across cohorts. Report cohort support, aggregation weights and changing composition at each event time.

## Endpoint Binning
- [ ] Justify any pooling of distant leads or lags, state the restrictions it imposes and show which periods contribute to each bin.

## Pre-Trends Assessment
- [ ] State the reference period. Exclude the normalized coefficient from tests. A baseline contrast cannot diagnose anticipation in that period. Examine earlier unaffected periods and assignment timing.
- [ ] Plot estimable leads with intervals and assess the joint null using their covariance. Report which economically relevant differences the data can rule out. If there are no estimable leads, disclose that limitation.
- [ ] Investigate divergent preperiod paths, anticipation and selection. Neither test outcome establishes the counterfactual post-treatment path. Include sensitivity to plausible departures, with the restriction and target specified. See [Roth on pretesting](https://www.aeaweb.org/articles?id=10.1257/aeri.20210236).

## Post-Treatment Dynamics
- [ ] Are effects immediate or gradual?
- [ ] Is there a level shift or a trend change?
- [ ] Do effects persist, fade, or grow over time?
- [ ] Interpretation depends on the mechanism

## Inference
- [ ] Justify clustering from assignment, sampling, serial dependence and shared shocks.
- [ ] Check effective cluster counts and the validity of any bootstrap under this design.
- [ ] Distinguish pointwise intervals from simultaneous bands for the event path and from sensitivity intervals under trend violations.

## Presentation
- [ ] Plot: point estimates with 95% CIs by event time
- [ ] Horizontal line at zero
- [ ] Vertical line at treatment onset (between $e=-1$ and $e=0$)
- [ ] Clear axis labels: "Periods Relative to Treatment" on x-axis

## Robustness Checks
- [ ] Alternative reference period (e.g., $e=-2$ instead of $e=-1$)
- [ ] Alternative number of leads/lags
- [ ] Alternative estimator (if staggered: CS vs. SA vs. BJS)
- [ ] Placebo event: fake treatment timing
- [ ] Rambachan-Roth honest CIs under trend violations
- [ ] Exclude always-treated units
- [ ] Alternative comparison group (never-treated vs. not-yet-treated)
