# Review Execution Contract

Use this contract for review scope, independence, and permitted investigation. `framework/rules/permissions.md` owns role dependencies; `framework/rules/quality.md` owns required/pending, passed, failed, justified N/A, scoring, and readiness gates. The user's current request and host permissions govern execution.

## Modes and Coverage

- **Comprehensive audit:** Default for a requested review within its stated scope. Complete every applicable phase/category, even after a fatal finding. Put consequential findings first; an invalid design or proof blocks approval, not independent checks of inference, citations, code, or exposition.
- **Quick triage:** Use only for an explicit triage request or a narrowly defined spot check. It may stop at the requested decisive finding. List the unreviewed coverage and do not label the result a full audit or release clearance.
- **Remediation verification:** Inspect the current artifacts against the prior report, independently reproduce the claimed fixes where feasible, and check directly affected regressions. Label this mode; prior findings are inputs, not evidence that a fix works. A request for a fresh full audit still requires comprehensive coverage.

Record evidence and applicability for each required check. Missing tools, missing artifacts, or a check not yet performed leave it pending. N/A requires a substantive scope or paper-type reason. When a dependency prevents a particular calculation, state it and complete the other checks; do not convert absence of evidence into a pass.

## Independence and Packets

For a blind review, provide the target artifacts and necessary source evidence (strategy, data definitions, code, outputs, bibliography, format rules), the requested scope, and the applicable rubric. Exclude creator self-assessments, repair narratives, prior critic verdicts, and research-journal judgments. Referees do not see each other's reports until editorial synthesis.

A remediation packet may include the previous report and a factual list of changed files. Label it remediation rather than blind. Use an isolated context when the host supports one. If the reviewer inherits production history or earlier conclusions, disclose that limitation and call the review independent within the available context, not blind.

## Investigation and File Ownership

Critics may read source artifacts, inspect data and logs, verify citations through available tools, and write independent checking scripts or derived outputs in an authorized isolated temporary directory. They may save review reports in the agreed report location. Inspect a script's side effects before running it; redirect outputs to the temporary workspace or use a safe copy. Do not run an unmodified pipeline that writes into production or protected inputs merely to obtain a review score.

Critics never edit the production manuscript, analysis code, data, promotion ledger, or substantive research artifacts they evaluate. Suggested fixes belong in the report; production changes remain with the creator. An unavailable verification tool is a disclosed limit, not a reason to invent an API, change host permissions, or skip the remaining review.

## Findings and Completion

Anchor findings to source locations and observed evidence. Distinguish a demonstrated defect, a missing required check, and an optional improvement. Keep methodological safeguards and language-specific numerical checks; do not penalize a file for another language's conventions.

Report review mode, scope, actual checks performed, evidence, unresolved dependencies, and remaining coverage. Only verified results may support a final gate under `quality.md`. Self-checks and partial audits do not replace required independent review, and a passing review does not authorize promotion, commits, publication, or external messages.
