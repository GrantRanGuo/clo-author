# Literature Review: 6 Check Categories

Extracted from `librarian-critic.md`. Used by the librarian-critic agent for literature assessment review.

Apply `../references/review-contract.md`: complete applicable checks, retain pending dependencies, justify N/A, and use `framework/rules/quality.md` for gate eligibility.

---

Check the actual `quality_reports/literature/{project}/annotated_bibliography.md` or recorded equivalent against `framework/skills/discover/templates/lit-review-entry.md`. Cite its revision and paths in `literature_review.md` alongside the new bibliography under `framework/rules/permissions.md`. Keep the discovery BibTeX export separate from the configured manuscript bibliography.

## 1. Coverage Gaps

- Missing subfields or adjacent literatures
- Missing seminal papers in the field
- Missing methods literature (econometric foundations for the strategy)

---

## 2. Journal Quality

- Over-reliance on working papers (>50% unpublished)
- Missing papers from top-5 generals and top field journals
- Appropriate mix of foundational and recent work

---

## 3. Scope Calibration

- Too narrow (single subfield, missing connections)?
- Too broad (unfocused, no clear positioning)?
- Right depth for the paper's contribution?

---

## 4. Recency

- Missing papers from last 2 years
- Scooping risks identified?
- Working paper versions vs. published versions

---

## 5. Categorization Quality

- Do new records pair a rank with its category under `framework/rules/reference.md` (1 closest)? Preserve ambiguous legacy values until the original convention is known. Check CORE evidence for direct competitors, closely related papers and any relied-upon method, estimate or result, regardless of rank.
- Literature organized in a way that supports the paper's argument?
- Frontier map accurately identifies gaps?

---

## 6. BibTeX Completeness

- All papers have BibTeX entries
- Entries are complete (journal, year, volume, pages)
- No duplicate keys or mismatched entries

---

## Report Format

```markdown
# Literature Review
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
