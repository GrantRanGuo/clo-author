---
paths:
  - "quality_reports/plans/**"
  - "quality_reports/specs/**"
  - "quality_reports/pipeline_state.json"
---

# Workflow: Scope, Planning, and Completion

## Authorization and planning

Use `framework/CONTRACT.md` for authority and authorization. A request to perform work authorizes the ordinary, reversible steps needed to complete it. An approved plan covers its stated scope across phases and sessions; a workflow's generic approval checkpoint does not create another pause. Respect a user-requested plan-only boundary or checkpoint.

For nontrivial work, record a short plan in `quality_reports/plans/` with scope, assumptions, files/artifacts, checks, and status. Update an existing applicable plan instead of restarting it. Use the native planning interface when useful and available. Routine fixes need no separate requirements document or approval ceremony.

Ask only when missing information changes a consequential research choice, the authorized scope, or a protected action. Examples include the estimand, data access terms, sample/timing definitions, and which result to promote. Resolve implementation choices from the request and evidence; state reasonable assumptions. Continue independent authorized work while a necessary answer is pending. Prepare a concrete diff, candidate output, or bounded proposal before requesting the remaining decision.

Use `templates/requirements-spec.md` when competing requirements need a durable record, not merely because a task is long or touches many files. Mark unresolved items as assumptions or blockers, identifying exactly which work depends on them.

For review-only or assessment-only tasks, execution means gathering evidence and producing the report. Findings authorize recommendations, not production repairs. The steps below apply repairs only when the user's task also authorizes them.

## Execute the scoped workflow

1. Identify needed artifacts and dependencies in `framework/rules/permissions.md`. Existing equivalent project artifacts can satisfy them; do not replay earlier phases just to reproduce package filenames.
2. Implement the authorized work. Use workers and their independent critics for substantial research artifacts as specified in `framework/rules/agents.md`; parallelize only independent work allowed by the active host.
3. Review and verify the affected artifacts. Match checks to the task: execution for numerical code, compilation for changed LaTeX, links/content checks for documentation, and the requested coverage for audits. Check raw-input and promotion protections when affected.
4. Resolve findings within scope. Recheck changed or invalidated evidence; do not rerun passed checks without a reason. Record remaining required checks as pending or failed under `framework/rules/quality.md`.
5. Report the result, actual verification, and unresolved limitations. Advance through already-authorized phases when their dependencies are met. Scores establish readiness; they never authorize commits, pushes, publication, messages, promotion, or memory writes.

Use the escalation protocol in `agents.md` when review stops converging. A retry count triggers diagnosis of the obstacle, not a request for permission to do an already-authorized repair. Preserve explicit time/cost limits and avoid repeating an unchanged failed attempt.

## Direct tasks and proportional review

Every skill except the full `/new-project` pipeline can run directly. Apply dependencies to the artifact being produced: reviewing existing work does not require successful prior reviews; proofreading an introduction does not require estimation; data inspection does not require a completed strategy memo. A direct invocation does not waive provenance, numerical evidence, or promotion controls.

Small reversible maintenance and presentation fixes can be completed locally with relevant checks, without inventing an independent score or dispatching the research pipeline. Statistical construction, identification, proofs, and numerical manuscript claims still need the applicable independent review before downstream research approval. A user-requested comprehensive audit stays comprehensive even if its first check fails.

“Handle it” or “just do it” asks for follow-through within scope. It is not a blanket grant for protected or external actions.

## Context and handoff

Keep the active plan and any material findings recoverable as work progresses. Use `framework/rules/logging.md` and `/checkpoint` when a handoff is requested or needed. Do not force compaction, a fresh session, or a fixed turn count between phases. Use only context controls available in the host, and do not make durable memory or external writes solely because compaction is approaching.

After compaction, continue from the current user request, active plan, and relevant saved evidence. Read the applicable pipeline state if it exists and verify facts that may have changed. Avoid replaying all logs, profiles, and skills or announcing recovery boilerplate when the next authorized action is clear.
