---
paths:
  - "framework/agents/**"
  - "quality_reports/reviews/**"
  - "quality_reports/pipeline_state.json"
---

# Agents: Independent Production and Review

## Dispatch and ownership

Use `framework/rules/permissions.md` for role pairs, inputs, outputs, and escalation routes. Use the active host adapter to select actual available roles/tools; a missing named role is not a license to invent a tool. Preserve configured model and reasoning settings.

Substantial research artifacts require independent review before downstream acceptance. Schedule the paired critic when dispatching their producer. A narrow correction can use focused review of its impact; a small reversible maintenance fix can use local verification without a made-up score. Full project orchestration and explicitly requested independent audits retain their required reviewers. Do not dispatch the full research team merely to read a file or fix formatting.

Give each worker a bounded scope and explicit file/artifact ownership. Parallel workers must know they share the workspace and must preserve others' changes. Wait for actual prerequisite outputs before dispatching dependent work. Keep review reports and evidence separate from production artifacts.

## Independence and permitted investigation

Creators produce artifacts and may run their own checks; only independent reviewers provide critic scores. Critics must not repair production code, rewrite the manuscript, alter source data, or promote results. They may inspect files, browse authoritative sources, and write/run independent recomputation scripts in authorized isolated temporary locations. They may write their own review report and supporting review evidence. Check commands for output/cache side effects; use copies or redirected outputs to keep production unchanged.

For review mode, packet contents, and reporting, load `framework/skills/review/references/review-contract.md`. Blind review requires an isolated context without creator reasoning, prior verdicts, or the other referee's report. If the host cannot provide that isolation, disclose the limitation; do not call a history-inheriting child blind. Remediation review may receive prior findings and change summaries and must independently verify them.

The editor, rather than the orchestrator, synthesizes the domain and methods referee reports. The orchestrator coordinates progress and gates, never substitutes its own score or editorial judgment for the assigned reviewer.

## Nonconverging work

After three unsuccessful worker/critic rounds on the same issue, diagnose why it remains unresolved and use the escalation route in `permissions.md`. This is a checkpoint against repeating failed attempts, not an automatic user approval pause or a limit on finishing authorized work. A concrete, evidence-backed repair within scope can continue. A consequential choice, unavailable prerequisite, explicit budget, or changed scope needs the corresponding decision; keep independent work moving.

Record the unresolved finding, attempts, evidence, and next dependency. Never replace failure with a passing self-score, erase a finding merely to advance, or ask the user to declare an unproven theorem true.
