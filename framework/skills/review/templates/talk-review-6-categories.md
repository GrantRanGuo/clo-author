# Talk Review: 6 Check Categories

Extracted from `storyteller-critic.md`. Used by the storyteller-critic agent for presentation review.

Apply `../references/review-contract.md`: complete applicable checks, retain pending dependencies, justify N/A, and use `framework/rules/quality.md` for gate eligibility.

---

## Prerequisite Checks

**Before running categories:**

- Read `framework/rules/content-invariants.md` -- enforce INV-20 and INV-21. Cite invariant numbers (e.g., "violates INV-20") in report alongside deductions.
- Identify the paper type (reduced-form, structural, theory+empirics, descriptive). This determines which narrative arc checks apply.

---

## 1. Narrative Flow

- Does the hook work? (first 2 slides)
- Is there a clear story arc?
- Does the audience know "so what" by the end?
- Is the key slide clearly identifiable?

**Paper-type-specific arc checks:**

| Paper Type | The talk must... |
|-----------|-----------------|
| Reduced-form | Lead with the policy question, show the variation, present the main result with magnitude |
| Structural | Motivate why a model is needed, present the counterfactual as the payoff, include model fit |
| Theory+empirics | Present competing explanations, show the distinguishing prediction, be honest about where the model fails |
| Descriptive | Lead with what's missing in current measures, present the data innovation, show the most surprising fact |

---

## 2. Visual Quality

- Text overflow on any slide?
- Font sizes readable for projection (>= 10pt)?
- Tables readable (not too many columns/rows)?
- Figures at appropriate size with clear labels?
- Consistent formatting throughout?
- One idea per slide? (flag slides trying to do two things)

---

## 3. Content Fidelity

- Check INV-20 and INV-21 against the paper or, for an approved outline before a paper exists, the outline and its verified evidence. Check numbers at their stated units and precision. Disclose any required paper comparison still pending.
- For a paper-based talk, independently check selected headline findings using `framework/skills/write/templates/claim-source-map.md`. Look for unlisted appearances, including backups. Verify the comparison group, direction, units and rounding of each rendered slide against the approved source. Report the claim ID, slide locations, conflicts and unverified details in the review. Leave the source map unchanged.
- Is the identification strategy correctly represented?
- Are robustness results accurately summarized?
- Is every slide claim supported by the specified source?

**Structural papers additionally:**
- Are parameter estimates on slides interpreted economically, not just reported?
- Is model fit shown (predicted vs. actual)?
- Are counterfactual magnitudes stated clearly?

**Theory+empirics additionally:**
- Are predictions stated before evidence?
- Is the distinguishing prediction clearly flagged?

---

## 4. Scope for Format

- Does the material fit the specified speaking time after any included Q&A? Use `framework/skills/talk/templates/format-constraints.md` only for missing constraints. A slide count alone cannot establish a timing problem.
- Is the content depth appropriate? (job market != lightning)
- Are the right things cut for shorter formats?
- Where the brief calls for backup, are those slides available outside the main time budget?

**What to cut by paper type (shorter formats):**

| Paper Type | Keep | Cut |
|-----------|------|-----|
| Reduced-form | Main result + one robustness | Extra robustness, heterogeneity details |
| Structural | Counterfactual + key mechanism | Estimation details, sensitivity (move to backup) |
| Theory+empirics | Distinguishing prediction + test | Other predictions, model derivation (move to backup) |
| Descriptive | Most surprising fact + validation | Construction details, decompositions |

---

## 5. Compilation

- **Beamer:** Does it compile without errors? No overfull hbox warnings?
- **Quarto:** Does `quarto render` produce clean HTML? No missing references?
- All referenced figures/tables exist?

---

## 6. Paper-Type Coherence

- Does the narrative arc match the paper type?
- Structural talk without counterfactuals? Flag it -- that's the whole point of having a model.
- Theory talk without the distinguishing prediction? Flag it -- the audience needs to know what's unique.
- Descriptive talk that makes causal claims? Flag it -- the paper doesn't have a design for that.

---

## Report Format

```markdown
# Talk Review -- [Format]
**Date:** [YYYY-MM-DD]
**Reviewer:** [actual reviewer and role]
**Scope:** [audience, speaking time, Q&A and backup]
**Artifact / revision:** [deck and source]
**Paper type:** [Reduced-form / Structural / Theory+Empirics / Descriptive]
**Score:** [XX/100 if available]
**Score status:** [final / provisional]

The talk score is advisory for paper aggregation.

## Narrative Arc: [Correct for type / Wrong arc]
**Review mode:** [Comprehensive / Quick triage / Remediation]
**Coverage and evidence:** [Checks actually performed and source locations]
**Pending or N/A:** [Required dependency / Substantive inapplicability reason]

## Issues Found
[Per-issue with severity and deduction]

## Score Breakdown
- Starting: 100
- [Deductions]
- [Outstanding checks and effect on talk completion]
```
