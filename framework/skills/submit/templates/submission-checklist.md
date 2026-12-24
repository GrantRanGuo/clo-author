# Pre-Submission Checklist

## Quality Gates
- [ ] Canonical submission thresholds in `framework/rules/quality.md` met
- [ ] Both original referee reports match the assignment, reviewed revision and handoff hashes
- [ ] The version 2 scorecard names the saved verifier report and its SHA-256. The report check returned `MATCHED` for this revision. All cited logs and exclusions were independently checked
- [ ] `framework.quality_gate` ran with `--gate submission` on this revision and exited 0 with `PASSED`. All warnings are visible and required reconciliations complete
- [ ] Every required review and verification check passed for current artifacts; exclusions have substantive reasons
- [ ] Current verification report covers the applicable checks in `framework/skills/submit/templates/audit-10-checks.md` with no failures or pending requirements

## Manuscript

Apply the documented journal and project requirements. Record any departure from the formatting defaults below. Preserve evidence, citation and result checks.

- [ ] Abstract meets the applicable limit (INV-5)
- [ ] Required codes and keywords present (INV-6)
- [ ] All tables have notes (INV-1)
- [ ] All figures have notes (INV-2)
- [ ] Table rules follow the applicable style (INV-3)
- [ ] Notation consistent throughout (INV-7)
- [ ] Numbers in text match tables (INV-11)
- [ ] Fresh build succeeds with citations and references resolved and warnings assessed
- [ ] Bibliography, package order and cross-references follow the configured build and target style (INV-9, INV-10)

## Replication Package

Check the applicable computational artifacts. Record a substantive reason for each exclusion under `framework/rules/quality.md`.
- [ ] README meets the applicable replication requirements
- [ ] All scripts run from clean state
- [ ] Data dictionary included
- [ ] Computational requirements documented
- [ ] License specified
- [ ] Master script exists and runs end-to-end

## Submission Materials
- [ ] Cover letter drafted
- [ ] Authors confirmed all applicable declarations, including exclusivity where required
- [ ] Target journal confirmed
- [ ] Formatting matches journal requirements
- [ ] Author information complete
- [ ] Significance stars match journal convention (INV-4)
