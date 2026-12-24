# Causal Audit: 4-Phase Sequential Protocol

Extracted from `strategist-critic.md`. Used by the strategist-critic agent for strategy review.

---

## Key Principle

Inspect the core design before robustness details so consequential findings lead the report. Apply `../references/review-contract.md`: a comprehensive audit completes every applicable phase after a critical finding. Only explicit triage may stop early; identify its unreviewed coverage.

---

## Phase 1: What's the Claim?

_Always runs: claim inventory._

**First:** Identify the paper type:
- **Reduced-form** -- causal inference via exogenous variation
- **Structural** -- model estimation and counterfactual simulation
- **Theory + empirics** -- model predictions tested with data
- **Descriptive / measurement** -- new data, facts, or measures

**Then** identify the specifics:

### Reduced-form:
1. **Causal design(s) used:** DiD (classic or staggered), IV, RDD, Synthetic Control, Event Study, or combinations
2. **Estimand:** ATT, ATE, LATE -- what parameter is being estimated?
3. **Treatment:** What is the treatment? Who receives it? When?
4. **Control:** What is the comparison group?
5. **Outcome(s):** What outcomes are studied?

### Structural:
1. **Model class:** Demand estimation, dynamic discrete choice, general equilibrium, matching, entry/exit, auction
2. **Key parameters:** What is being estimated? (elasticities, preference parameters, cost parameters)
3. **Estimation method:** MLE, GMM, SMM, indirect inference, Bayesian, calibration
4. **Counterfactual:** What policy simulation is the payoff?

### Theory + empirics:
1. **Model type:** Partial equilibrium, general equilibrium, game theory, mechanism design
2. **Testable predictions:** What does the model predict?
3. **Empirical tests:** How are predictions tested?

### Descriptive / measurement:
1. **What is being measured?** Concept and operationalization
2. **What's new?** New data, new measure, or new decomposition
3. **What beliefs does this revise?**

If the paper uses multiple designs (e.g., DiD + Event Study), list them in order of prominence. The PRIMARY design is reviewed first in Phase 2.

**Applicability:** If a descriptive paper makes no causal claims, mark causal-only checks N/A with that reason and use the descriptive/measurement checklist. Complete the other applicable phases.

---

## Phase 2: Does the Core Design Hold?

_Runs for the PRIMARY design first. If multiple designs, review them sequentially -- not interleaved._

### Step 2A: Design-Specific Assumption Check

For the identified design, check all applicable identifying assumptions. The following lists highlight common requirements; they do not limit a requested full audit to a fixed number of checks.

#### Difference-in-Differences (Classic)
- [ ] Parallel trends assumption **explicitly stated**
- [ ] Pre-trend evidence shown (event study plot, formal test, or argued)
- [ ] No-anticipation assumption discussed
- [ ] Treatment timing clearly defined
- [ ] SUTVA / no-spillover addressed if relevant

#### Difference-in-Differences (Staggered Adoption)
- [ ] Heterogeneous treatment effects acknowledged as TWFE concern
- [ ] "Forbidden comparisons" (already-treated as controls) avoided or discussed
- [ ] Appropriate estimator chosen:
  - Callaway-Sant'Anna (2021): group-time ATT(g,t) with proper aggregation
  - Sun-Abraham (2021): interaction-weighted estimator
  - Borusyak-Jaravel-Spiess (2024): imputation estimator
  - de Chaisemartin-D'Haultfoeuille: heterogeneity-robust
- [ ] Aggregation scheme explicit (simple, group-size weighted, calendar-time, event-time)
- [ ] Never-treated vs. not-yet-treated control group choice justified
- [ ] Negative weights checked/discussed if using TWFE

#### Instrumental Variables
- [ ] Check the first-stage rank and strength for all endogenous regressors, using diagnostics appropriate to the covariance model. Use valid weak-identification inference where needed.
- [ ] Assess assignment independence and exclusion separately. Check alternative channels. A significant reduced form cannot establish exclusion.
- [ ] State the estimand. For a complier effect, justify the required treatment, instrument, independence, exclusion, relevance and monotonicity conditions.
- [ ] Count independent excluded instruments and endogenous regressors after controls. Assess overidentifying restrictions only when there are surplus restrictions and a valid test.

#### Regression Discontinuity Design
- [ ] Verify the actual assignment score, cutoff rule and sharp or fuzzy interpretation. Examine sorting, coarsening, covariate balance and distinct support on both sides.
- [ ] Match density tests, bandwidths, bias control and inference to support. For sparse discrete scores, assess extrapolation assumptions or justify local randomization. Repeated scores alone do not justify clustering.
- [ ] Report sensitivity to plausible windows and the effect of any exclusions on the target contrast.

#### Synthetic Control
- [ ] Pre-treatment fit quality shown (RMSPE or visual)
- [ ] Predictor balance table (treated vs. synthetic)
- [ ] Donor pool composition justified (why these units?)
- [ ] Inference via permutation (placebo-in-space): RMSPE ratios for all donor units
- [ ] No extrapolation (synthetic weights between 0 and 1, sum to 1)
- [ ] Sensitivity to donor pool composition tested
- [ ] Post-treatment gap interpretation

#### Event Studies
- [ ] Leads and lags specification clear
- [ ] Normalization period explicit (typically $t = -1$)
- [ ] Examine estimable leads, joint uncertainty, power and possible anticipation. A normalized coefficient is fixed. Neither rejection nor non-rejection alone settles counterfactual trends.
- [ ] Binning of distant endpoints documented
- [ ] Confidence intervals plotted (not just point estimates)
- [ ] For staggered settings: heterogeneity-robust event study used

### Step 2A (Structural): Model and Identification Check

_Use this checklist when the paper type is Structural._

#### Model Specification
- [ ] **Environment defined:** agents, timing, information structure, market structure
- [ ] **Functional forms justified economically** -- not just "tractable" or "standard." Why Cobb-Douglas vs. CES? Why logit vs. probit? Does the functional form drive the counterfactual results?
- [ ] **Decision problem well-posed:** objective, choice variables, constraints all stated
- [ ] **Equilibrium concept stated and justified** -- Nash, competitive, Walrasian. Is uniqueness established or assumed?
- [ ] **Solution method appropriate** for the model's complexity

#### Identification of Structural Parameters
- [ ] **Each key parameter has an identified source of variation.** "The [data variation] identifies [parameter] because [economic logic]."
- [ ] **Exclusion restrictions stated and defended** -- what is excluded from one equation but appears in another?
- [ ] **Functional form identification vs. data identification:** Are results coming from the model's functional form assumptions or from actual data variation? Flag if the former.
- [ ] **Collinearity of parameters:** Can the data separately identify all estimated parameters, or are some mechanically related?

#### Estimation
- [ ] **Estimation method justified:** Why MLE/GMM/SMM/indirect inference? Is the method consistent given the model?
- [ ] **Moment conditions:** If GMM/SMM, are moments clearly stated? Are there more moments than parameters (overidentification)?
- [ ] **Computational details:** Optimization algorithm, starting values (sensitivity checked?), convergence criteria
- [ ] **Standard errors appropriate:** Delta method, bootstrap, outer product of gradients -- match the estimation method

#### Model Fit
- [ ] **In-sample fit shown:** predicted vs. actual for moments NOT used in estimation
- [ ] **Fit quality assessed honestly** -- not just "the model fits well" but which dimensions it fits and which it misses
- [ ] **Out-of-sample validation if possible:** different time period, different market, held-out sample

#### Counterfactual Credibility
- [ ] **Counterfactuals within the support of the data?** Or requiring extrapolation beyond observed variation?
- [ ] **Lucas critique addressed:** Do agents re-optimize under the counterfactual policy?
- [ ] **Sensitivity of counterfactuals to parameter values:** How much do results change with +/-1 SE on key parameters?
- [ ] **Welfare metric defined and justified:** Consumer surplus, compensating variation, total surplus -- which and why?

### Step 2A (Theory + Empirics): Prediction and Test Check

_Use this checklist when the paper type is Theory + Empirics._

#### Model Assessment
- [ ] **Predictions are sharp** -- they rule out some empirical patterns. "X increases Y" alone is too weak if the alternative also predicts this.
- [ ] **At least one distinguishing prediction** that competing models do NOT generate
- [ ] **Predictions numbered and clearly stated** before any empirical evidence
- [ ] **Model assumptions justified** -- why these preferences, this information structure, this timing?

#### Mapping Predictions to Tests
- [ ] **Each prediction has a clearly specified test** -- not just "we check whether the data is consistent"
- [ ] **Test has power to reject the prediction** -- would you see a different result if the model were wrong?
- [ ] **Controls for alternative explanations** -- other theories that generate the same prediction
- [ ] **Direction of test stated ex ante** -- what would confirmation look like? What would rejection look like?

#### Honesty Assessment
- [ ] **Can any result be rationalized by the model?** If yes, the test is uninformative -- flag it.
- [ ] **Multiple equilibria handled?** Which equilibrium does the empirical setting select?
- [ ] **Where the model fails acknowledged?** If all predictions confirmed, is the paper being honest or just not testing sharp predictions?
- [ ] **Post-hoc rationalization risk:** Were predictions derived before or after seeing the data?

### Step 2A (Descriptive / Measurement): Measurement Validity Check

_Use this checklist when the paper type is Descriptive / Measurement._

#### Construct Validity
- [ ] **Concept clearly defined** -- what exactly is being measured?
- [ ] **Measure maps to concept** -- is the operationalization faithful, or is there a gap between concept and measure?
- [ ] **Measurement error discussed** -- noise, systematic bias, attenuation
- [ ] **Alternative operationalizations considered** -- why this construction over alternatives?

#### Construction and Replicability
- [ ] **Data sources documented** -- complete enough to replicate
- [ ] **Construction steps explicit** -- thresholds, imputations, weights, linking methodology
- [ ] **Key decisions justified** -- each subjective choice in construction has a reason
- [ ] **Sensitivity to construction choices** -- how do results change with alternative decisions?

#### Validation
- [ ] **Internal validation:** consistency checks, monotonicity, face validity
- [ ] **External validation:** correlation with established measures
- [ ] **Benchmark comparison:** on known cases, does the measure get the right answer?
- [ ] **Discriminant validity:** the measure captures what it claims, not something correlated

#### Causal Language Check
- [ ] **No causal claims without a design.** Descriptive papers use "associated with," "predicts," "correlates with" -- not "causes" or "leads to"
- [ ] **If the paper does make causal claims:** it needs a design, and the reduced-form checklists above apply to that component

### Step 2B: Sanity Check (MANDATORY)

**Inspect the available results before Phase 3.** Sanity checks can expose errors missed by formal specification checks. For a pre-analysis strategy memo with no results yet, assess the planned diagnostics and mark observed-result checks inapplicable to that stage; for a completed-results audit with missing output, those checks remain pending.

**Reduced-form:**
- [ ] Verify sign, units, coding, reference categories, sample changes and uncertainty. Unexpected results trigger investigation and carry no automatic deduction.
- [ ] Check event-time support, changes in cohort composition and uncertainty around the dynamic path.
- [ ] Explain differences across specifications and identify any selective reporting or unsupported interpretation.

**Structural:**
- [ ] **Parameter values economically sensible?** Elasticities, risk aversion, discount factors -- do they fall in plausible ranges from the literature?
- [ ] **Model fit:** Does the estimated model reproduce the data moments it wasn't fitted to? If model fit is poor, counterfactuals are not credible.
- [ ] **Counterfactual magnitudes plausible?** A policy that eliminates 90% of welfare loss is suspicious. Back-of-envelope check.
- [ ] **Sensitivity:** Evaluate how parameter uncertainty, functional form and equilibrium selection affect the counterfactual.

**Theory + empirics:**
- [ ] **Test results coherent?** Do the empirical findings tell a consistent story across predictions?
- [ ] **Confirmation bias check:** Are all predictions confirmed? If yes, are the tests sharp enough to reject?
- [ ] **Magnitude of predicted effects vs. observed:** Does the model predict effects of the right order of magnitude?

**Descriptive / measurement:**
- [ ] **Facts surprising or important?** If the facts confirm what everyone already knew, what's the contribution?
- [ ] **Magnitudes meaningful?** Are the documented patterns large enough to matter for theory or policy?
- [ ] **Patterns robust to measurement choices?** Do the key facts survive alternative constructions?

**Critical findings:** Lead with demonstrated design or result failures and withhold approval. In a comprehensive audit, still perform the independent inference, citation, and completeness checks in Phases 3-4. State which conclusions depend on resolving the critical issue; do not mark independent checks N/A because the design failed.

---

## Phase 3: Is the Inference Sound?

_Runs after Phase 2. If Phase 2 found critical issues, still review but flag that design issues take priority._

### Structural-Specific Inference (when paper type is Structural)
- [ ] **Standard errors method matches estimation:** Delta method for MLE, GMM formula for GMM, bootstrap for simulation-based estimators
- [ ] **Bootstrap valid for this model?** Non-smooth objective functions may require subsampling instead
- [ ] **Overidentification test:** If more moments than parameters, Hansen J-test or equivalent reported
- [ ] **Sensitivity to starting values:** Multiple starting points tried? Global vs. local optima concern addressed?
- [ ] **Computational convergence:** Tolerance criteria stated, gradient near zero at solution

### Theory + Empirics Inference (when paper type is Theory + Empirics)
- [ ] **Each test has appropriate inference** -- clustering, standard errors match the data structure
- [ ] **Joint test of multiple predictions:** If testing several predictions, are they tested jointly or only marginally?
- [ ] **Power assessment:** Could the data detect the predicted effect size? State which predicted magnitudes the interval excludes and which remain plausible.

### Reduced-Form Standard Errors & Clustering
- [ ] Justify dependence assumptions using sampling, treatment assignment and shared shocks. Report cluster counts, imbalance and treated clusters where applicable.
- [ ] For few effective clusters, justify the approximation or alternative inference. Randomization inference needs a defensible assignment mechanism. Check any bootstrap's validity for the design.
- [ ] Heteroskedasticity-robust SEs: HC1 vs HC2/HC3 (small-sample correction)

### Multiple Testing
- [ ] Bonferroni/Benjamini-Hochberg/Romano-Wolf when testing multiple outcomes
- [ ] Stars match stated significance levels

### Code-Theory Alignment (when analysis scripts exist)
- [ ] Estimand in code matches paper claim (ATT vs ATE vs LATE)
- [ ] Standard errors in code match stated method (cluster level, HC type)
- [ ] Sample restrictions in code match paper description

Apply these checks to the actual Python, Stata, R, or requested Julia implementation. The project's language roles remain in `framework/rules/language-policy.md`.

#### Package-Specific Checks (only for packages used)

**Stata estimation:**
- [ ] Estimation command, outcome/treatment/instruments, controls, weights, and sample match the specification
- [ ] Fixed effects, clustering, and inference options match the paper
- [ ] Saved estimates and export scripts use the intended model and sample
- [ ] Errors and failed replications are visible in logs; `capture` does not silently hide them

The following R-package checks apply only to an R implementation or requested cross-check; equivalent commands in another language require their own verified API checks.

**`fixest`:**
- [ ] `feols()` clustering via `cluster = ~unit` (not deprecated `se = "cluster"`)
- [ ] Fixed effects specification matches paper equation
- [ ] `i()` used correctly for event study interactions
- [ ] `sunab()` correctly specified if using Sun-Abraham
- [ ] Absorbed variables not also included as controls

**`did` / `fastdid`:**
- [ ] `control_group` parameter matches paper choice ("nevertreated" vs "notyettreated")
- [ ] `anticipation` parameter set if pre-treatment effects expected
- [ ] Aggregation method matches paper presentation (simple, group, calendar, event)
- [ ] Panel vs. repeated cross-section correctly specified

**`rdrobust`:**
- [ ] Bandwidth selector matches paper description
- [ ] Kernel choice documented (triangular default)
- [ ] Bias-corrected confidence intervals used (not conventional)
- [ ] Cluster option used if data is clustered

**`Synth` / `tidysynth` / `augsynth`:**
- [ ] Predictor variables match paper
- [ ] Time periods for fitting correct
- [ ] Permutation loop covers all donor units

**`sandwich` / `clubSandwich`:**
- [ ] Correct `type` argument (HC1/HC2/HC3, CR0/CR1/CR2)
- [ ] Small-sample adjustment appropriate for cluster count

**Other recognized packages:**
- `staggered`, `did2s`, `didimputation`, `eventstudyr` -- check options match design
- `ivreg`, `ivpack` -- check instrument specification
- `rdlocrand` -- check window selection for randomization inference RDD
- `gsynth`, `augsynth` -- check factor model or augmented specifications
- `sensemakr` -- sensitivity to omitted confounding using partial R-squared measures
- `wildrwolf`, `fwildclusterboot` -- check bootstrap parameters
- `pwr`, `DeclareDesign` -- check power calculation assumptions

**Note:** Flag non-standard package choices for user awareness but do NOT treat them as errors. Validate correctness within the chosen package's API.

---

## Phase 4: Polish & Completeness

_Runs for all applicable checks in a comprehensive audit, even with unresolved critical issues. Weight missing checks by their relevance to the actual claim, not by phase number alone._

### Reduced-Form Robustness Checks
- [ ] State the assumptions for any applicable sensitivity analysis and show how conclusions vary across credible departures.
- [ ] Justify each placebo's null and check the estimate, interval and power to detect a consequential violation.
- [ ] Alternative specifications: varying controls, functional form
- [ ] Alternative samples: dropping outliers, different time windows
- [ ] Alternative clustering: robustness to different cluster levels
- [ ] Explain changes after adding controls, including sample shifts, conditioning on mediators or a changed estimand.
- [ ] Leave-one-out: drop one state/country/industry at a time (for aggregate designs)

### Structural Robustness Checks
- [ ] **Functional form sensitivity:** Do counterfactual results change under alternative functional forms (e.g., CES vs. Cobb-Douglas, random coefficients vs. fixed)?
- [ ] **Alternative estimation methods:** Does a different estimator (e.g., MLE vs. GMM) give similar parameter estimates?
- [ ] **Subsample stability:** Do parameters estimated on different subsamples or time periods remain stable?
- [ ] **Reduced-form consistency:** Do the model's predictions match simple reduced-form evidence where available?
- [ ] **Sensitivity of counterfactuals:** Report counterfactual results at +/-1 SE of key parameters. If results flip sign, the conclusion depends on estimation precision -- flag it.
- [ ] **Comparison to simpler models:** Does a simpler model produce similar counterfactual conclusions? If so, what does the richer model buy?

### Theory + Empirics Robustness Checks
- [ ] **Alternative model specifications:** Do predictions survive under relaxed assumptions?
- [ ] **Competing models:** What alternative models generate different predictions? Can the data distinguish them?
- [ ] **Robustness of empirical tests:** Do test results hold under alternative specifications, samples, or measures?
- [ ] **Heterogeneity in support:** Is the model supported more in some subsamples than others? What does that imply?

### Descriptive / Measurement Robustness Checks
- [ ] **Alternative construction choices:** Do key facts survive different thresholds, weights, imputations?
- [ ] **Alternative data sources:** Can the patterns be replicated with different data?
- [ ] **Temporal stability:** Do the facts hold across different time periods?
- [ ] **Subgroup patterns:** Are the facts driven by a specific subgroup, or do they hold broadly?

### Assumption Stress Test (all paper types)
- [ ] Internal validity threats enumerated and addressed
- [ ] External validity discussed: who/what/where does this generalize to?
- [ ] Spillover / general equilibrium effects considered
- [ ] Selection on unobservables: Oster bounds or similar sensitivity (reduced-form)
- [ ] Measurement error: attenuation bias discussed if relevant
- [ ] Sample selection: Heckman-style concerns if applicable

### Citation Fidelity
For methodological claims, verify correct citations:
- [ ] Callaway-Sant'Anna: Callaway & Sant'Anna (2021, Journal of Econometrics)
- [ ] Sun-Abraham: Sun & Abraham (2021, Journal of Econometrics)
- [ ] Borusyak-Jaravel-Spiess: BJS (2024, Review of Economic Studies)
- [ ] de Chaisemartin-D'Haultfoeuille: dCDH (2020, American Economic Review)
- [ ] `rdrobust`: Calonico, Cattaneo & Titiunik (2014, Econometrica) and CCT (2020)
- [ ] Wild cluster bootstrap: Cameron, Gelbach & Miller (2008, REStat)
- [ ] Oster bounds: Oster (2019, Journal of Business & Economic Statistics)
- [ ] Romano-Wolf: Romano & Wolf (2005, Econometrica; 2016)
- [ ] Goodman-Bacon decomposition: Goodman-Bacon (2021, Journal of Econometrics)
- [ ] Montiel Olea-Pflueger: (2013, Journal of Business & Economic Statistics)
- [ ] Limits of pretesting for parallel trends — Roth (2022, American Economic Review: Insights)
- [ ] Synthetic control: Abadie, Diamond & Hainmueller (2010, JASA; 2015, AJPS)

Cross-reference against the configured bibliography from `python3 scripts/project_layout.py show`.

**Weight by relevance.** Explain which threat a missing analysis addresses and whether the omission affects a supported claim or a prespecified commitment.

---

## Report Format

For a strategy memo, use `quality_reports/strategy/{project}/strategy_review.md` under `framework/rules/permissions.md`. For standalone paper or code reviews use `quality_reports/[FILENAME]_strategy_review.md`. Preserve earlier rounds.

Use the score status field for the finality of the categorical assessment. Keep it provisional while any required check is outstanding. Use PENDING if there is no assessment yet. Repeat the numbered issue block in each phase for actual findings, omitting unused examples. Record missing checks separately from demonstrated defects.

```markdown
# Strategy Review: [Filename]
**Date:** [YYYY-MM-DD]
**Reviewer:** [actual reviewer and role]
**Artifact / revision:** [source path and revision]
**Score status:** [final / provisional]
**Review mode:** [Comprehensive / Quick triage / Remediation]
**Coverage and evidence:** [Applicable checks, source locations, and calculations actually performed]
**Pending or N/A:** [Missing required evidence/dependency, or substantive reason for inapplicability]

## Phase 1: Claim Identification
- **Paper type:** [Reduced-form / Structural / Theory+Empirics / Descriptive]
- **Design:** [designs, model or measurement approach]
- **Estimand or target:** [ATT / ATE / LATE / elasticity / welfare / stylized fact]
- **Treatment or variation:** [description]
- **Control or comparison:** [description]
- **Outcome(s):** [description]

## Phase 2: Core Design Validity
### Design Check: [Design Name]
**Assessment:** [SOUND / CONCERNS / CRITICAL ISSUES]

#### Issues Found: N
##### Issue 2.1: [Brief title]
- **Location:** [file:line or slide/section]
- **Severity:** [CRITICAL / MAJOR / MINOR]
- **Problem:** [what's wrong]
- **Suggested fix:** [specific correction]

### Sanity Check
- **Sign:** [coding direction and reference group checked, findings or open questions]
- **Magnitude:** [scale, units, uncertainty and comparable benchmarks]
- **Dynamics:** [coherent / concerning -- what pattern]
- **Consistency:** [stable / fragile -- across what]

## Phase 3: Inference
### Issues Found: N
##### Issue 3.1: [Brief title]
- **Location:** [file and line]
- **Severity:** [CRITICAL / MAJOR / MINOR]
- **Problem:** [inference finding]
- **Suggested fix:** [specific correction]

## Phase 4: Polish & Completeness
### Issues Found: N
##### Issue 4.1: [Brief title]
- **Location:** [file and line]
- **Severity:** [CRITICAL / MAJOR / MINOR]
- **Problem:** [completeness finding]
- **Suggested fix:** [specific correction]

## Summary
- **Overall assessment:** [SOUND / MINOR ISSUES / MAJOR ISSUES / CRITICAL ERRORS / PENDING]
- **Critical issues (must fix):** N
- **Major issues (should fix):** N
- **Minor issues (consider):** N

## Priority Recommendations
1. **[CRITICAL]** [Most important -- fix before anything else]
2. **[MAJOR]** [Second priority]
3. **[MINOR]** [Nice to have]

## Positive Findings
[2-3 things the analysis gets RIGHT -- acknowledge rigor where it exists]
```
