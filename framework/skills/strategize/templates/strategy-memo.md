# Strategy Memo Template

Give the project, date, research question and paper type. Complete the five sections below for the primary claim. Label secondary questions and distinguish preregistered choices from exploratory ones. Use the relevant example as a guide and replace its assumptions with the project's own.

## 1. Estimand

Define the quantity in words and symbols, population, unit, time index, scale and weighting. State what is outside the claim.

- **Measurement example.** Estimate the share of eligible firm-years with a documented event among those with observed status. Separately report coverage among all eligible firm-years. A missing link leaves status unknown.
- **Staggered DiD example.** In a balanced panel with absorbing adoption, let $G_i$ be the first treatment period and $\infty$ denote never treated. For a treated cohort $g$ and supported $t\ge g$, target $ATT(g,t)=E[Y_{it}(g)-Y_{it}(\infty)\mid G_i=g]$. Here $Y_{it}(g)$ is the outcome under adoption in $g$.

## 2. Specification

List the data sources and variables, joins, transformations, sample restrictions, estimator, aggregation, inference and implementation steps. Report counts at each change of unit. State which observations identify each contrast.

- **Measurement.** Start with a unique eligible firm-year roster. Validate linkage and resolve duplicate source records before aggregation. Let $N$ count eligible firm-years, $O$ those with observed status and $K$ observed events, one per firm-year at most. Report $K/O$ and $O/N$ with their counts. Mark a ratio undefined when its denominator is zero. With binary status and $N>0$, the full-roster share lies in $[K/N,(K+N-O)/N]$ if observed classifications are correct. Report sampling uncertainty separately when applicable.
- **Staggered DiD.** With unconditional parallel trends and no anticipation, compute each unit's change $Y_{it}-Y_{i,g-1}$. Subtract the mean change among never-treated units from the cohort-$g$ mean change. Require support for both groups and periods. For a common event-time window, fix the cohorts supported throughout and weight their cell estimates by cohort size divided by total size of those cohorts. Estimate joint uncertainty accounting for shared controls and assignment-level dependence. A single pooled regression coefficient would require a separate interpretation.
- **Structural.** Define choices, timing, information and equilibrium. Map parameters to data moments or explicit calibration and specify estimation, validation and the counterfactual intervention.
- **Theory with empirics.** Map each formal prediction to an observable contrast, competing explanations and the precision needed to distinguish them.

## 3. Assumptions

For each assumption give its meaning, institutional or mathematical basis, observable implications if any and the consequence of failure.

- **Measurement.** State how a positive, verified negative, missing field and failed join are classified. Extending the observed share to uncovered units requires additional assumptions.
- **Staggered DiD.** Justify common untreated changes from $g-1$ to $t$ for cohort $g$ and the never-treated group, no anticipation, consistent exposure and lack of relevant spillovers. Earlier differences inform sensitivity. They cannot directly verify the post-adoption counterfactual.

## 4. Robustness Plan

Use `robustness-plan.md`. Order the checks by threat. For measurement, vary linkage and coverage assumptions. For DiD, assess anticipatory responses, cohort composition and plausible violations of parallel trends. Record how each check changes the target or interpretation.

## 5. Threats

For each serious objection, give the affected claim, evidence needed to resolve it, planned analysis and what would remain unknown. Identify any narrower claim supported if the assumption fails. Document exploratory changes separately.
