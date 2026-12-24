# Independent referee report · Version 1

Use one Markdown report per role. Copy the block below without its fences. Replace the title with `# Domain Referee Report` or `# Methods Referee Report`. Keep the field names and section headings. Use one line per field and write `None` where a list is empty.

Copy the paper title and the exact artifact and revision identifier from the assignment. State the round and any limits to isolation. Use `domain` for the domain rubric and `methods/<paper type>` for the methods rubric. If the assigned paper type is inconsistent with the study, flag that conflict for resolution.

Read the selected entry in `framework/referee_rubrics.json`. Copy its five dimension IDs and percentage weights into the table. For example, a reduced-form methods row could read `| identification | 35% | 75 | Table 2 pools two treatments. |`. Use 0–100 points, including decimals. Leave unavailable points blank and explain the gap. A genuine zero needs evidence. Do not total, round, or add a headline score. The coordinator runs the calculation after the reviews return.

Use `final` for complete checks, `failed` for an established blocker, and `provisional`, `pending` or `stale` for unfinished or outdated work. Record blockers and pending checks independently. Leave the recommendation `Pending` if required work is incomplete. Explain the recommendation on its merits. Only the editor decides.

```markdown
# [Domain / Methods] Referee Report
**Reviewer:** [domain-referee / methods-referee]
**Assignment:** [reviewer identity, journal and disposition]
**Date:** [YYYY-MM-DD]
**Paper:** [title]
**Artifact / revision:** [exact shared identifier]
**Paper type:** [reduced-form / structural / theory-only / theory-empirics / descriptive]
**Rubric:** [domain or methods/<paper type>]
**Rubric version:** 1
**Review mode:** [round, scope and isolation limits, including inherited context]
**Coverage and evidence:** [sources read and checks completed]
**Pending checks:** [None or required work still outstanding]
**Exclusions:** [None or inapplicable checks with reasons]
**Blocking findings:** [None or established blockers with evidence]
**Score status:** [final / provisional / pending / stale / failed]
**Recommendation:** [Accept / Minor Revisions / Major Revisions / Reject / Pending]

## Summary

[Assess the contribution, methods and execution. Explain your recommendation.]

## Dimension Scores

| Dimension | Weight | Score | Notes |
|---|---:|---:|---|
| [id_1] | [weight_1]% | [points_1] | [specific evidence and reasoning] |
| [id_2] | [weight_2]% | [points_2] | [specific evidence and reasoning] |
| [id_3] | [weight_3]% | [points_3] | [specific evidence and reasoning] |
| [id_4] | [weight_4]% | [points_4] | [specific evidence and reasoning] |
| [id_5] | [weight_5]% | [points_5] | [specific evidence and reasoning] |

## Major Issues

1. **[Issue title]** — [Evidence, consequence and suggested remedy]
   - **What would change my mind:** [Specific evidence, test or analysis]

## Minor Issues

[Issues and suggested fixes, or None.]

## Questions for the Authors

[Questions that would clarify the evidence, or None.]

## What the Paper Gets Right

[Specific strengths supported by the paper.]
```

Number each major issue and keep the `**What would change my mind:**` line for each one. Write `None` if there are no major issues. Domain reports add `## Missing Literature`. Methods reports add `## Sanity Check Results` and `## Technical Suggestions`. If an item has no findings, state that explicitly.

For remediation, begin `Review mode` with `Remediation` and append `## R&R Mode Addendum`. For each prior concern identify its status (resolved, partially resolved or not addressed) and the current evidence. List new concerns separately. Score only the current revision and preserve the original report.
