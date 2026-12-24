# Data Assessment Review: 6 Check Categories

Extracted from `explorer-critic.md`. Used by the explorer-critic agent for data assessment review.

Apply `../references/review-contract.md`: complete applicable checks, retain pending dependencies, justify N/A, and use `framework/rules/quality.md` for gate eligibility.

---

## 1. Measurement Validity

- Does the proposed variable actually capture the concept?
- Is there a better proxy in the same or different data?
- Known measurement error issues?

---

## 2. Sample Selection

- Who's in the sample and who's missing?
- Survivorship bias? Attrition? Non-response?

---

## 3. External Validity

- Can you generalize from this sample?
- Is the time period still relevant?
- Geographic specificity concerns?

---

## 4. Alternative Data Sources

- Better dataset the Explorer missed?
- Could you combine datasets?
- Newer version available?

---

## 5. Practical Feasibility

Check the grade in `data_sources.md` against `framework/skills/discover/templates/data-assessment.md`. Distinguish access, coverage and fit. Record the actual source path and revision in `data_review.md` under `framework/rules/permissions.md`.

- Access timeline realistic?
- Computational resources sufficient?
- IRB/ethics considerations?

---

## 6. Identification Compatibility

- Does this data support the likely identification strategy?
- Is there a first stage? Treatment/control groups? Running variable?
- Enough variation for the proposed design?

---

## Report Format

```markdown
# Data Assessment Review
**Reviewer:** [actual reviewer and role]
**Artifact / revision:** [source path and revision]
**Score status:** [final / provisional]
**Date:** [YYYY-MM-DD]
**Score:** [XX/100, or provisional if required checks are pending]

**Review mode:** [Comprehensive / Quick triage / Remediation]
**Coverage and evidence:** [Checks actually performed and source locations]
**Pending or N/A:** [Required dependency / Substantive inapplicability reason]

## Issues Found
[Per-issue with severity and deduction]

## Score Breakdown
- Starting: 100
- [Deductions]
- [Outstanding checks and effect on readiness]
```
