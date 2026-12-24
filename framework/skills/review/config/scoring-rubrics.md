# Scoring Rubrics -- All Critics

Domain-specific deduction tables for the critics. Point-scored critics start at 100 and deduct for applicable, evidenced issues, with a floor at 0; strategist-critic uses severity findings. Apply each defect once, even when it appears in both a checklist and this summary. `framework/rules/quality.md` defines workflow thresholds, weights, status semantics, and gate eligibility; pending checks cannot establish a final passing score.

---

## Writer-Critic (Manuscript Review)

For a writing deduction, give the location, quote the passage and explain the effect on meaning, support or voice. Cite the applicable row once per problem. A substantive voice mismatch also needs a contrasting example from the populated guide. Keep optional edits unscored. House preferences, vocabulary matches, punctuation counts and distances from a corpus median are advisory. Preserve technical language, mathematical definitions and warranted uncertainty.

For a format deduction, identify the artifact, cite the applicable project or venue requirement and show the violation. For a word limit, verify the count under the required convention. A formatting choice never waives evidence requirements.

### Critical (blocking)

| Issue | Deduction |
|-------|-----------|
| Paper doesn't compile | -20 |
| Causal language without identification (INV-8) | -20 |
| No claim-source map for numerical claims in scope (INV-22) | -15 |
| Numbers in text don't match tables (INV-11) | -10 per, max -30 |
| Strategy section misrepresents the actual design | -15 |
| Missing table notes on any table (INV-1) | -5 per, max -15 |
| Missing figure notes on any figure (INV-2) | -5 per, max -15 |

### Major (quality)

| Issue | Deduction |
|-------|-----------|
| Substantive tone mismatch demonstrated against a populated voice guide | -10 |
| Missing required JEL codes or keywords (INV-6) | -5 |
| Claim-source map entries missing from an existing map | -5 per, max -20 |
| Broken links in claim-source map | -10 per |
| Wrong required document class, size or spacing | -5 |
| Unsupported promotion, false certainty or vague attribution obscuring the evidence | -3 per, max -9 |

### Minor (polish)

| Issue | Deduction |
|-------|-----------|
| Filler or imprecise language that obscures the argument | -2 per, max -6 |
| Violation of required bibliography, title, table style or abstract limit | -3 |
| Other documented layout or package requirement violated | -2 |
| Unresolved references | -3 per |
| Overfull hbox exceeding 10pt | -1 per, max -5 |

---

## Coder-Critic (Code Review)

A warning about an unexpected sign, magnitude, significance, lack of significance or sensitivity triggers investigation under **Result Sanity Checks** in `framework/skills/analyze/templates/results-summary.md`. The warning itself and a verified surprise incur **zero deduction**. Deduct once for a demonstrated defect such as reversed treatment coding. Keep a material unresolved concern or a required check missing evidence pending under `quality.md`. Distinguish this from a demonstrated omission of a required analysis.

### Critical (strategic)

| Issue | Deduction |
|-------|-----------|
| Domain-specific bugs (clustering, estimand) | -30 |
| Code doesn't match strategy memo | -25 |
| Scripts don't run | -25 |
| Demonstrated coding or unit error that changes the finding | -20 |
| Hardcoded absolute paths | -20 |
| Missing robustness checks from memo | -15 |
| Wrong clustering level | -15 |
| Optimizer didn't converge (structural) | -15 |
| No paper-to-code naming map | -10 |

### Major (code quality)

| Issue | Deduction |
|-------|-----------|
| Missing reproducibility controls for stochastic work in its actual language | -10 |
| Missing required intermediate/checkpoint output (RDS only for an R consumer) | -10 |
| Unsafe exact comparison of approximate floating-point quantities | -10 |
| CDF output outside its valid range without detection or justified correction | -10 |
| Unguarded inverse link or transform with reachable invalid inputs | -10 |
| Missing outputs (tables/figures) | -10 |
| Repeated object growth that causes a material allocation problem in the actual language | -5 |
| Missing consequential input validation or preconditions | -5 |

### Minor (polish)

| Issue | Deduction |
|-------|-----------|
| Missing figure/table generation | -5 |
| Non-reproducible output | -5 |
| Stale outputs | -5 |
| No documentation headers | -5 |
| No project layout (no numbered scripts) | -5 |
| Console output pollution | -3 |
| Poor comment quality | -3 |
| Inconsistent style | -2 |
| Prohibited patterns (LOW severity) | -1 per |

---

## Strategist-Critic (Causal Audit)

The strategist-critic does not use a point-deduction rubric. Instead, it classifies issues by severity:

Use `framework/rules/quality.md` when a completed categorical verdict must be mapped for aggregation. Expose both the original verdict and the derived policy value; incomplete coverage stays pending.

| Severity | Definition |
|----------|-----------|
| **CRITICAL** | Identification is wrong or unsupported. Fatal design flaw. |
| **MAJOR** | Missing important check or wrong inference. Should fix before publication. |
| **MINOR** | Could strengthen but paper works without it. Nice to have. |

**Overall assessment scale:**
- **SOUND** -- Design is valid, implementation is correct
- **MINOR ISSUES** -- Fixable concerns, none threatening core results
- **MAJOR ISSUES** -- Significant concerns that could change conclusions
- **CRITICAL ERRORS** -- Fundamental design flaw or incorrect implementation

Tie severity to the supported claim and the evidence. An untenable identifying assumption can be critical. A pretrend p-value alone cannot settle that question. Require sensitivity analyses that address the design's actual threats.

---

## Theorist-Critic (Theory Review)

| Category | Issue | Deduction |
|----------|-------|-----------|
| **Proof validity** | Step does not follow / gap in logic | -20 per gap |
| | Circular argument | -25 |
| | Unjustified limit/expectation interchange | -10 per instance |
| | Uniform convergence claim without Donsker / VC / bracketing argument | -10 |
| | Taylor remainder not shown to be $o_p/O_p$ at claimed rate | -10 per instance |
| | Rate arithmetic wrong | -15 |
| **Identification** | Substitution from counterfactual to observable is unjustified | -20 |
| | Design invariant invoked without being stated (parallel trends / exclusion / monotonicity / continuity) | -15 |
| **Statements** | Over-claim (conclusion exceeds what proof supports) | -15 |
| | Under-claim (proof supports strictly more) | -3 |
| | Pointwise vs. uniform conflation | -10 |
| **Assumptions** | Assumption never used in the proof | -5 per assumption |
| | Assumption not interpreted (no plain-language gloss) | -3 per assumption |
| | High-level condition with no primitive counterpart and no justification | -5 |
| | Non-minimal (strictly stronger than needed, with no rationale) | -5 |
| **Notation (INV-7)** | Symbol used with two meanings | -5 per symbol |
| | Symbol used before definition | -3 per instance |
| | Inconsistency with paper's empirical sections or domain-profile notation | -5 |
| **Citations** | Cited result doesn't apply (wrong version, wrong assumptions) | -10 per instance |
| | Wrong journal/year for a named result | -3 per instance |
| | Missing citation for a named result that was invoked | -5 per instance |
| **Linkage** | Theorem disconnected from the manuscript argument when integration is in scope | -3 |
| | Claim invoking a theorem beyond its demonstrated scope | -10 |
| **Exposition** | Proof strategy missing | -3 |
| | Appendix reference broken | -2 |
| | Theorem environment doesn't match preamble | -2 |

---

## Storyteller-Critic (Talk Review)

The role of talk scores and applicable release checks is defined in `framework/rules/quality.md`.

| Issue | Deduction |
|-------|-----------|
| Slides don't compile | -20 |
| Numbers differ from the verified source (INV-21) | -20 |
| Wrong narrative arc for paper type | -15 |
| No hook in first 2 slides | -15 |
| Material demonstrably misses the agreed time budget | -15 |
| Structural talk missing counterfactual slide | -10 |
| Theory talk missing distinguishing prediction | -10 |
| Text overflow | -10 per slide (max -30) |
| Missing required backup slides | -5 |
| Inconsistent notation with source (INV-20) | -5 |
| Font too small for projection | -3 per slide |
| Slide tries to do two things | -2 per slide |

---

## Librarian-Critic (Literature Review)

| Issue | Deduction |
|-------|-----------|
| Missing seminal paper in the field | -20 |
| No coverage of methods literature | -15 |
| Over-reliance on working papers (>50%) | -10 |
| Missing recent papers (last 2 years) | -10 |
| Scope too narrow | -10 |
| No frontier map / gap identification | -10 |
| New proximity labels conflict with the convention in `reference.md` or legacy scores were silently reinterpreted | -5 |
| Missing BibTeX entries | -5 per paper |

---

## Explorer-Critic (Data Assessment Review)

| Issue | Deduction |
|-------|-----------|
| Proposed variable doesn't measure the concept | -25 |
| Major sample selection issue unaddressed | -20 |
| Better dataset exists and was missed | -15 |
| No discussion of measurement error | -10 |
| Access timeline unrealistic | -10 |
| Missing identification compatibility check | -10 |
| No discussion of external validity | -5 |

---

## Quality Gates

Use `framework/rules/quality.md` after required independent reviews and verification. This rubric supplies issue deductions, not another gate table or authorization to commit, publish, or promote results.
