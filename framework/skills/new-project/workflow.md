# New Project

Run the requested full research pipeline from a research topic, existing project state, or `interactive` interview. Use the active host adapter for workflow invocation and delegation.

## Start from the authorized scope

Read `framework/rules/workflow.md`, `permissions.md`, `agents.md`, and `quality.md` if not loaded. They own authorization, dependencies, review requirements, and thresholds; this skill does not define separate phase gates.

Record or update the project plan in `quality_reports/plans/`. Reuse the user's research specification and approved decisions. If the task is plan-only, stop at the requested plan; otherwise proceed with authorized work. Ask for consequential missing research choices, not facts already supplied. Infer data-in-hand versus discovery from the request and inspect the registered read-only mirror when relevant. Create only needed directories, with Python preparation and Stata estimation following `language-policy.md`.

## Coordinate the requested artifacts

1. **Discovery:** use `/discover interview` when an interview is requested or the research intent remains materially unclear. Run literature and data discovery independently when useful. Record evidence gaps; sufficient existing project artifacts can satisfy the inputs.
2. **Strategy and theory:** use `/strategize` for the design and its independent review. Add `/strategize theory` when formal results are part of the paper. A critical proof gap blocks acceptance but the comprehensive review continues all independent applicable checks. Resolve consequential assumptions with the PI when not already specified.
3. **Analysis and writing:** use `/analyze` for the accepted design and `/write` for the requested sections. Data construction precedes dependent estimation; nonnumerical writing can proceed independently. Numerical manuscript claims require actual reviewed evidence and the PI-authorized promotion for the specific output used.
4. **Review:** obtain the applicable component reviews and verification, then use `/review --peer` for independent domain and methods reports. The editor synthesizes the editorial decision. Apply the review execution contract for context isolation; disclose if a review cannot be blind.
5. **Submission preparation:** when within the requested scope, use `/submit target`, `package`, and `final`. Verification is an input to final readiness, not gated by a pre-existing aggregate. Publication or external delivery still needs the applicable authorization.

At each handoff apply the artifact dependencies in `permissions.md` and readiness rules in `quality.md`. Required unreviewed/stale work stays pending. Use a justified not-applicable status only when the component is outside this paper's scope. Maintain recoverable pipeline state per `lifecycle.md`; resume from current evidence rather than repeating completed phases.

## Decisions and reporting

The plan's authorization persists across phases. Pause only at a user-requested checkpoint, consequential unanswered research choice, changed scope, or protected action not yet authorized. A result-promotion decision belongs to the PI; no score promotes a result automatically. Continue independent work while a dependent decision is pending.

Report progress and final results with actual evidence, remaining blockers, and the next dependency. Follow the user's requested level of detail. `gotchas.md` covers known routing mistakes; consult it when relevant.
