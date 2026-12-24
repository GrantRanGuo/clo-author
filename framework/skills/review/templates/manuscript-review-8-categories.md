# Manuscript Review: 8 Check Categories

Used by the writer-critic agent for manuscript review. Apply `../references/review-contract.md` and `framework/rules/quality.md`; deductions apply to evidenced defects, not to unperformed checks.

---

## Prerequisite Checks

**Before running categories:**

- Read `framework/rules/content-invariants.md` -- enforce INV-1 through INV-13 and INV-22. Cite invariant numbers (e.g., "violates INV-3") in report alongside deductions.
- Read `framework/rules/working-paper-format.md` and identify the documented project or venue requirements. House defaults alone carry no deduction.
- Identify the paper type (reduced-form, structural, theory+empirics, descriptive) from the strategy memo or the manuscript itself. This determines which checks apply.
- Match the review scope and applicable project/journal format. A section fragment need not contain a document class, abstract, or entire paper; verify its integration when that is in scope.

---

## 1. Structure and Flow

- Does the paper follow the standard section order for its paper type?
- Does each paragraph have a single identifiable argument move (motivation, result statement, mechanism, qualification, etc.)?
- Are transitions between sections coherent?
- Does the introduction contribution statement appear in the first 2 pages?
- Is there a roadmap? (Optional but if present, is it one sentence?)
- Does the conclusion restate the main finding with effect size?

**Paper-type-specific:**

**Reduced-form:** Introduction follows: motivation -> question -> stakes -> identification preview -> result -> literature positioning?

**Structural:** Introduction includes model preview -> estimation/counterfactual preview -> key counterfactual result -> literature?

**Theory + empirics:** Introduction includes theory preview -> empirical preview -> literature positioning?

**Descriptive:** Introduction includes data/measurement innovation -> key fact -> why it matters -> literature?

---

## 2. Claims and Evidence

- Every empirical claim is supported by a table, figure, or citation
- No orphan claims (assertions without evidence)
- Numbers in text, tables and figures agree at each display's units and precision (INV-11)
- Effect sizes stated with units ("4.2 percentage points", not "the coefficient is significant")
- Comparisons to prior literature include specific magnitudes from cited papers
- No stale numbers (values that don't match current output files)

**Claim-source map verification (INV-22):**
- Does `quality_reports/claim_source_map_{project}.md` or its recorded project equivalent exist for numerical claims in scope? If required but absent: -15
- For an existing map, check every numerical claim in scope against `framework/skills/write/templates/claim-source-map.md`. Deduct 5 per missing entry up to 20. Record the actual revision, reviewer, evidence and findings in the report. Leave the source map unchanged.
- For selected headline findings, independently search for omitted appearances and check each in-scope display against its original source cell, including comparison group, direction, conversion and rounding. Report affected IDs, locators and coverage gaps. Apply existing deductions once per issue. When evidence is independently verified, a missing display detail alone carries no separate penalty or gate.
- Map entries point to files that exist? -10 per broken link
- Compare each manuscript display to the mapped source at the display's units and precision. Deduct 5 per confirmed mismatch.
- Project findings trace to actual approved output and active promotion entries with matching hashes; literature numbers trace to verified citation/page/table locators. A prose-only section with no numerical claims does not need invented map entries.

---

## 3. Identification Fidelity

- Does the empirical strategy section accurately describe the strategy memo's design?
- No overclaiming: causal language only in papers with causal designs (INV-8)
- Assumptions named and stated formally (parallel trends, exclusion restriction, continuity, etc.)
- Threats acknowledged -- no "our results are robust to all concerns"
- Estimand clearly stated (ATT, ATE, LATE, or equivalent)

**Paper-type-specific:**

**Reduced-form:** Design-specific elements present (pre-trends for DiD, first stage for IV, bandwidth for RDD, event definition for ES)?

**Structural:** Identification argument maps data moments to parameters? Estimation method justified?

**Theory + empirics:** Testable predictions numbered and linked to evidence?

**Descriptive:** No causal language. Patterns described as correlations or associations.

---

## 4. Writing Quality

Use `framework/skills/write/templates/cleanup-patterns.md` as editing prompts. Locate and quote the sentence, name the defect and explain what it obscures or overstates. Preserve defined terms such as financial leverage, mathematical definitions, citations and warranted uncertainty. Repetition, punctuation and sentence length alone reveal neither authorship nor a defect.

Apply the writer rubric in `framework/skills/review/config/scoring-rubrics.md` once per evidenced problem. For example, a claim that one sample establishes a universal mechanism needs a scope qualification. A repeated name for the same estimator supports precision.

---

## 5. LaTeX and Format

Check the target requirements, configured class, bibliography and cross-references under `framework/rules/working-paper-format.md`. Cite the governing requirement for a deduction. Document supported overrides such as a journal's BibTeX style. Check reader-facing notes, units, captions and evidence regardless of rendering conventions. Report missing requirements separately from optional suggestions.

---

## 6. Compilation

For compilation checks, use a current affected build or compile safely in a temporary workspace. An unavailable tool/input is pending, not a demonstrated compile failure or a pass. Do not repeat an unchanged verified build without a reason.

- Does `python3 scripts/project_layout.py compile` succeed with the project configuration? A demonstrated build failure costs 20 points.
- All `\ref{}` and `\cref{}` references resolved (no "??" in output)? -3 per unresolved
- Check every citation form used by the project against the configured bibliography, including commands such as `\citep` or `\textcite`. Deduct 3 per missing key.
- Project result tables/figures exist in `manuscript/tables/` and `manuscript/figures/` **and are promoted** (active row and matching hash in `manuscript/PROMOTIONS.md`, INV-23)? -5 per missing or unledgered; a hash mismatch remains a blocking evidence defect
- No overfull hbox warnings exceeding 10pt? -1 per, max -5

---

## 7. Voice Fidelity

**Only scored when `framework/references/personal-style-guide.md` contains real content (not the template).**

Compare passages to the documented voice in context. Explain any substantive tone mismatch with examples from both. Respect the author's explicit preferences. A corpus statistic describes observed usage and supplies no instruction to match it. Check binding project or venue limits under format, using the specified counting convention. Preserve the precision of technical or multilingual text.

If the guide is absent or a template, mark optional voice comparison N/A. The Journal of Finance prose default in `framework/rules/content-standards.md` provides no personal calibration or basis for a deduction. If the user explicitly required exact calibration, mark that comparison pending, identify the missing target and continue other checks.

---

## 8. Notation Consistency

- Same symbol means the same thing everywhere (INV-7)
- Every symbol defined at first use
- Notation matches the strategy memo
- Subscript conventions consistent ($i$ for individual, $t$ for time, $g$ for group -- or whatever the paper uses, but consistent)
- Notation in tables matches notation in text

---

## Standalone Mode

Explicit `/review --proofread` covers applicable categories **4, 5, 6, 8**, with voice comparison when available or required. Flag factual inconsistencies noticed without claiming a full evidence audit. Default manuscript review and `/review --all` cover all **8 applicable categories**. The peer workflow uses its separate referee roles.

---

## Report Format

```markdown
# Manuscript Review -- [Project Name]
**Date:** [YYYY-MM-DD]
**Reviewer:** [actual reviewer and role]
**Paper type:** [Reduced-form / Structural / Theory+Empirics / Descriptive]
**Artifact / revision:** [manuscript and map revision]
**Score:** [XX/100 if available]
**Score status:** [final / provisional]
**Scope:** [Full manuscript / Targeted proofreading / Other explicit scope]
**Review mode:** [Comprehensive / Quick triage / Remediation]
**Coverage and evidence:** [Checks actually performed, artifact versions and locations]
**Pending or N/A:** [Required dependency / Substantive inapplicability reason]

## Structure and Flow: [COHERENT/ISSUES/MAJOR ISSUES]
## Claims and Evidence: [SUPPORTED/GAPS/UNSUPPORTED]
## Identification Fidelity: [FAITHFUL/OVERCLAIMED/MISREPRESENTED]
## Writing Quality: [CLEAR/ISSUES/NEEDS REWRITE]
- [For each defect, give location, quote, effect on the reader and applicable rubric row]
- [Optional suggestions, unscored]
## LaTeX and Format: [COMPLIANT/ISSUES/NON-COMPLIANT]
## Compilation: [PASSED/FAILED/PENDING/N/A with reason]
## Voice Fidelity: [MATCH/DRIFT/PENDING/N/A with reason]
## Notation Consistency: [CONSISTENT/INCONSISTENCIES]

## Score Breakdown
- Starting: 100
- [Each deduction once, with evidence and the applicable invariant, rubric row or documented requirement]
- [Outstanding checks and effect on readiness]

## Claim-Source Map Status
- Map exists: [YES/NO]
- Claims mapped: [X/Y]
- Broken links: [list]
- Reviewed map revision, checked entries, status and evidence [record]

## Completion and Escalation
[Required pending checks, blocking findings, and routing under permissions.md; gate calculation under quality.md]
```
