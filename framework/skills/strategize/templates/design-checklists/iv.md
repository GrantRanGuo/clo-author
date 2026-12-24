# Design Checklist: Instrumental Variables

## Estimand and assignment
- [ ] Define the treatment, outcome, instrument, comparison, population, sample, timing and controls. State the target effect or linear projection.
- [ ] Explain instrument assignment and why it is independent of the relevant potential outcomes and treatment responses under the proposed design, conditional on any predetermined controls. Check overlap.
- [ ] Defend exclusion separately. Identify direct effects, correlated interventions and spillovers. Give institutional evidence and the limitations of any negative controls.

## Relevance and rank
- [ ] Report first stages for each endogenous variable using the analysis sample and controls. Show direction, scale and uncertainty. Check whether the excluded instruments jointly span all endogenous dimensions after partialling out controls.
- [ ] Match weak-identification diagnostics and reference values to the number of endogenous regressors and the variance structure. A universal F threshold cannot certify identification.
- [ ] When strength is in doubt, use valid weak-identification inference, such as inversion of an appropriate Anderson–Rubin test. Report unbounded or disjoint sets as obtained. Changing the point estimator alone cannot resolve weak identification.

## Reduced form and interpretation
- [ ] Report the reduced form with the corresponding controls and sample. Its significance provides no test of exclusion. If $D=\pi Z+u$ and $Y=\beta D+\gamma Z+e$ with errors orthogonal to $Z$, the reduced-form slope is $\beta\pi+\gamma$. A direct effect can produce the entire association.
- [ ] For a binary instrument and treatment, justify consistency, independence, exclusion, a nonzero first stage and monotonicity before interpreting the Wald ratio as a complier average effect. Define compliers and the instrument contrast. For other settings, derive the interpretation and weights for the estimator actually used.
- [ ] Use an IV estimator with valid covariance estimates. Report sample, first stage, reduced form, IV estimate and uncertainty. Label any OLS comparison separately.

## Restrictions and sensitivity
- [ ] Count independent excluded instruments after controls and endogenous regressors. With full rank, two excluded instruments for two endogenous regressors give exact identification and no overidentification test. With surplus restrictions, justify the test and covariance assumptions. Rejection challenges the joint restrictions. Non-rejection cannot validate each instrument.
- [ ] Examine instrument subsets only when they still identify the parameters. Discuss changes in complier populations. For placebo outcomes or dates, explain the expected null and assess the range of violations consistent with the estimates.

See [Angrist and Imbens on local effects](https://www.nber.org/papers/t0118) and the [Stata IV postestimation manual](https://www.stata.com/manuals/rivregresspostestimation.pdf).
