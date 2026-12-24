# Submit

Submission pipeline with four modes covering journal selection through final verification.

**Input:** `$ARGUMENTS` — mode keyword, optionally followed by journal name.

---

## Modes

### `/submit target` — Journal Targeting
Get ranked journal recommendations.

**Agent:** Orchestrator (journal selection function)

Considers: contribution fit, methodology fit, audience fit, recent publications, desk rejection risk. Consults framework/references/domain-profile.md for journal tiers.

Output: Ranked list of 3 target journals with rationale.
Save to `quality_reports/journal_recommendations_[date].md`

### `/submit package` — Build Replication Package
Prepare the requested replication package using the target requirements or the AEA template as a starting point.

The Coder assembles the package. The coder-critic independently reviews substantive new or changed code. The Verifier checks the actual package and execution evidence.

Produces:
- Master script that runs all analyses end-to-end
- README with data sources, computational requirements, instructions
- Data documentation and codebook
- A program and output index, including any supplementary steps

Save under `replication/` in the configured manuscript directory unless the project specifies another location. Verify before claiming compliance.

### `/submit audit` — Audit Replication Package
Verify replication package completeness.

**Agent:** Verifier (submission mode — 10 checks)

Use the numbered checks in `framework/skills/submit/templates/audit-10-checks.md`. Save the filled `templates/verification-report.md` block in `quality_reports/verification_report.md` or the requested versioned report. Preserve originals. Run its read-only report check and report the observed state, digest, evidence, blockers and exclusions. An audit alone leaves the package unchanged.

### `/submit final [journal]` — Final Submission Gate
Full verification + score enforcement + submission checklist.

Workflow:
1. Identify applicable components under `framework/rules/quality.md`; reuse reviews only when their evidence matches the current artifacts, and complete missing or invalidated reviews
2. Run replication audit. Check the original with `python3 -B -m framework.verification_report quality_reports/verification_report.md --revision '<current reviewed revision>'` using the actual path. Use `--noncomputational` only for a theory-only paper with justified Code and Data exclusions. Bind that file, revision and SHA-256 in a new version 2 scorecard. Exit 0 with `MATCHED` is necessary for a passing verification row. Check the actual run evidence independently.
3. After verification, use the full submission policy in `framework/rules/quality.md`. Check each original report against the current artifacts. Keep required missing, stale or incomplete checks pending. Save a candidate `quality_reports/quality_gate_[date].md` from `templates/quality-report.md`, including the original referee paths, SHA-256 values from `framework.referee_handoff`, recommendations and exact scores. Preserve the review scope, revision, checks and exclusions.
4. Always run `python3 -B -m framework.quality_gate quality_reports/quality_gate_[date].md --gate submission --revision '<current reviewed revision>' --paper-type '<assigned-type>'` from project root, even without HTML. Substitute the actual values verified against the assignment and include `--remediation` for that round. Report the recorded decision, checked result, warnings, calculations and evidence limits. Require exit 0 and `PASSED` for the current revision. On a conflict, preserve the record and reconcile under `quality.md` before rechecking. A missing or failed command leaves readiness unverified.
5. Include the submission checklist and a draft cover letter for a passing final review when in scope. Mark unconfirmed declarations explicitly and obtain author confirmation before presenting them as facts. A failed or pending gate blocks readiness. Report blockers and continue independent authorized preparation.
6. Generate HTML or refresh a dashboard only when requested or part of the active deliverable. For those outputs use `python3 scripts/generate_html_report.py quality-gate quality_reports/quality_gate_[date].md` or `python3 scripts/generate_dashboard.py` as appropriate. Use the actual printed path. Open a browser only within scope.

---

## Bundled Resources (Level 3)

| Resource | Path | When |
|----------|------|------|
| Submission checklist | `templates/submission-checklist.md` | `/submit final` — pre-submission verification |
| Cover letter | `templates/cover-letter.tex` | `/submit final` — draft cover letter |
| Replication README | `templates/replication-readme.md` | `/submit package` — replication documentation |
| Audit checklist | `templates/audit-10-checks.md` | `/submit audit` — verifier submission mode |
| Verification report | `templates/verification-report.md` | Saved ten-check report for submission |
| Gotchas | `gotchas.md` | Always — known failure points |

---

## Principles
- **Use the canonical submission gate in `framework/rules/quality.md`.** Do not exclude missing reviews from the aggregate.
- **Verify current evidence.** Match reviews to artifact/input revisions rather than report dates alone.
- **A failing gate blocks readiness.** Authorized preparation may continue, with unresolved claims and checks clearly identified.
- **External submission needs authorization.** Preparation or a passing score does not authorize sending/publishing.
