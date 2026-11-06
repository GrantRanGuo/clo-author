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
Assemble AEA-compliant replication package.

**Agents:** Coder + Verifier

Produces:
- Master script that runs all analyses end-to-end
- README with data sources, computational requirements, instructions
- Data documentation and codebook
- Organized file structure per AEA standards
Save to `manuscript/replication/`

### `/submit audit` — Audit Replication Package
Verify replication package completeness.

**Agent:** Verifier (submission mode — 10 checks)

Checks:
1. Master script exists and runs
2. All tables reproduce
3. All figures reproduce
4. README complete
5. Data documentation present
6. Numbered script order
7. Dependencies listed
8. Runtime documented
9. Output paths match paper references
10. No hardcoded paths

### `/submit final [journal]` — Final Submission Gate
Full verification + score enforcement + submission checklist.

Workflow:
1. Identify applicable components under `framework/rules/quality.md`; reuse reviews only when their evidence matches the current artifacts, and complete missing or invalidated reviews
2. Run replication audit
3. After verification, evaluate the submission gate in `framework/rules/quality.md`; required missing, stale, or incomplete checks remain pending and block readiness
4. Save gate summary to `quality_reports/quality_gate_[date].md`
5. Generate HTML quality gate report and refresh dashboard:
```bash
python3 scripts/generate_html_report.py quality-gate quality_reports/quality_gate_[date].md
python3 scripts/generate_dashboard.py
```
6. If PASS: generate cover letter draft + submission checklist
7. If failed or pending: list blocking checks and continue independent authorized repairs or draft preparation; do not label the package submission-ready

---

## Bundled Resources (Level 3)

| Resource | Path | When |
|----------|------|------|
| Submission checklist | `templates/submission-checklist.md` | `/submit final` — pre-submission verification |
| Cover letter | `templates/cover-letter.tex` | `/submit final` — draft cover letter |
| Replication README | `templates/replication-readme.md` | `/submit package` — AEA-compliant README |
| Audit checklist | `templates/audit-10-checks.md` | `/submit audit` — verifier submission mode |
| Gotchas | `gotchas.md` | Always — known failure points |

---

## Principles
- **Use the canonical submission gate in `framework/rules/quality.md`.** Do not exclude missing reviews from the aggregate.
- **Verify current evidence.** Match reviews to artifact/input revisions rather than report dates alone.
- **A failing gate blocks readiness.** Authorized preparation may continue, with unresolved claims and checks clearly identified.
- **External submission needs authorization.** Preparation or a passing score does not authorize sending/publishing.
