# Quality Report: [Task] — [Date]

## Outcome
[What changed and why; current completion/readiness status. Claim a commit or merge only if it occurred.]

## Artifacts and Evidence
| Artifact / revision | Applicable check | State | Evidence |
|---|---|---|---|
| [Path/hash] | [Task-specific check or independent review] | passed / failed / pending / not_applicable | [Report/log and reason for exclusions] |

## Verification
[Commands and observed results, affected checks, unresolved limits. Use framework/rules/quality.md for any applicable research gate; do not invent a score for routine maintenance.]

## Remaining Work
[Required pending items and their dependencies, or none.]

## Optional readiness record

For a requested research gate, save the following block as `quality_reports/quality_gate_[date].md` without the example fences. Use the component names, weights and thresholds in `framework/rules/quality.md`. Include every submission component, giving a specific reason for each exclusion. For a commit or PR include each affected review and verification. Preserve each original verdict and identify the checked revision. Leave unavailable scores blank. A provisional score or incomplete required check keeps readiness pending.

Use the same revision identifier for the complete set of artifacts and each applicable row. Put component-specific paths in Evidence. Missing reviews or unavailable inputs remain pending. Include the original strategy assessment with the score mapped under `framework/rules/quality.md`.

For each applicable referee, use the original saved version 1 report. Copy the paper, assigned paper type, review round (`first` or `remediation`) and report SHA-256 values from the checked assignment and `framework.referee_handoff` output. Match the report's explicit `First round` or `Remediation` label. Omit those fields when no referee applies. Supply the role (`domain-referee` or `methods-referee`) as Reviewer, the actual recommendation as Verdict and the exact calculated final score as Score. Evidence must be one project-relative Markdown path under `quality_reports/`. Do not substitute a summary, a pasted return or an editorial decision.

For submission, use record version 2. Run `python3 -B -m framework.verification_report quality_reports/verification_report.md --revision '<reviewed revision>'` on the original saved report. Substitute the actual path and revision. Add `--noncomputational` only for a theory-only paper with justified Code and Data exclusions. Use the checked SHA-256 below. The Replication / verification row identifies `verifier`, the reviewed revision, audit scope, verdict, score and the same project-relative report path in Evidence. Only a complete passing audit with exit 0 and `MATCHED` can supply 100. Leave a pending score blank. Preserve old scorecards and reports separately. For commit or PR, omit the verification digest and retain the applicable standard verification checks.

Run `python3 -B -m framework.quality_gate` on the saved candidate as described in `framework/rules/quality.md`. Preserve warnings and both decisions. A recorded pass is provisional until verified for the current revision.

```markdown
# Quality Gate Summary
**Record version:** 2
**Date:** [YYYY-MM-DD]
**Scope:** [work covered by the reviews]
**Artifact / revision:** [specific version or hash under review]
**Paper:** [assigned title]
**Paper type:** [assigned paper type]
**Review round:** [first or remediation]
**Domain report SHA-256:** [domain handoff hash]
**Methods report SHA-256:** [methods handoff hash]
**Verification report SHA-256:** [verification report hash for submission]
**Gate requested:** [Commit, PR or Submission]
**Score status:** [final or provisional]
## Weighted Aggregate: [score/100 if available]
## Gate Result: [PASSED, PENDING, BLOCKED or FAILED]

| Component | Weight | Reviewer | Artifact / revision | Applicable check | Verdict | Score | Score status | State | Evidence | Reason |
|---|---:|---|---|---|---|---:|---|---|---|---|
| [component] | [weight] | [actual reviewer] | [revision] | [checks performed] | [original verdict] | [score] | [final or provisional] | [passed, failed, pending or not_applicable] | [report or log] | [dependency or reason for exclusion] |

## Blocking issues
[List unresolved dependencies and blocking findings, or write None.]
```
