# Design Checklist: Difference-in-Differences

## Classification
- [ ] **Classic (two-period, two-group)** or **Staggered (multiple adoption times)?**
- [ ] If staggered: is treatment timing plausibly exogenous?
- [ ] If staggered: is there a never-treated group?

## Estimator Selection (Staggered)

| Estimator | When to Use | R Package |
|-----------|-------------|-----------|
| Callaway-Sant'Anna (2021) | Group-time ATT, heterogeneous effects | `did::att_gt()` |
| Sun-Abraham (2021) | Interaction-weighted, event studies | `fixest::sunab()` |
| Borusyak-Jaravel-Spiess (2024) | Imputation, efficient under homogeneity | `didimputation` |
| de Chaisemartin-D'Haultfoeuille (2020) | Heterogeneity-robust | `DIDmultiplegt` |
| Gardner (2022) | Two-stage DiD | `did2s` |

For staggered timing, match the estimator to the target and assess heterogeneous effects. A single two-way fixed-effects slope may mix comparisons against already-treated cohorts and give some effects negative weights. Explain any use of that slope and show which contrasts identify it.

## Comparison Group
- [ ] Justify never-treated or not-yet-treated comparisons using support, timing, composition and institutional evidence. Exclude units in an anticipation window from untreated comparisons. Show where no eligible controls remain.

## Aggregation
- [ ] Simple average across (g,t) cells
- [ ] Group-size weighted
- [ ] Calendar-time aggregation
- [ ] Event-time aggregation (for event study)

## Parallel Trends and Anticipation
- [ ] State whose untreated outcome changes must be comparable, over which periods and conditional on what. Explain why this is credible. Inspect shocks, composition and timing.
- [ ] Identify the last genuinely untreated baseline. An omitted event time such as −1 is normalized to zero by construction. Test only estimable leads. With a single pretreatment period, report that changes in pretrends cannot be assessed.
- [ ] Examine preperiod contrasts, joint uncertainty, power against material deviations and sensitivity to departures from parallel trends. Rejection warrants investigation. Non-rejection may reflect imprecision. Avoid selecting specifications by pretest results.
- [ ] Compare announcement, implementation and exposure dates. If anticipation is plausible, define an earlier baseline and update controls, supported periods and the target effect.

## SUTVA / No Spillovers
- [ ] Can treatment of unit i affect outcomes of unit j?
- [ ] Geographic proximity: are treated and control units near each other?
- [ ] Market-level spillovers: do they share labor/product markets?
- [ ] If spillovers likely: consider donut-hole or cluster-level treatment

## Treatment Timing
- [ ] Is treatment an absorbing state (once treated, always treated)?
- [ ] Any treatment reversals? If so, standard methods may not apply.
- [ ] Treatment intensity variation? Consider continuous DiD.

## Inference
- [ ] Justify the dependence structure and clustering using treatment assignment, sampling and shared shocks. Consider serial dependence over time.
- [ ] Assess the number and size of independent clusters and treated clusters. Justify any small-sample correction or bootstrap. Use randomization inference only under a defensible assignment mechanism.

## Robustness Checks
- [ ] Alternative comparison group (never-treated vs. not-yet-treated)
- [ ] Alternative estimator (CS vs. SA vs. BJS)
- [ ] Placebo outcome (variable that should not be affected)
- [ ] Placebo treatment timing (fake earlier treatment date)
- [ ] Goodman-Bacon decomposition when applicable to the TWFE benchmark
- [ ] Leave-one-out: drop each treated cohort
- [ ] Alternative clustering levels
