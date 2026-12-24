# Strategize Skill -- Gotchas

Known failure points and edge cases for identification strategy design.

## Design Selection

- Start from the requested claim. For a measurement question, specify the eligible population, observed denominator, missingness and validation. Event timing by itself supplies no counterfactual.
- For staggered adoption, justify comparisons, support and aggregation. For any causal interpretation, defend the assumptions and state what remains open.

## Strategy Memo

- Strategy memo requires ALL five sections (Estimand, Specification, Assumptions, Robustness Plan, Threats) -- missing any one fails the strategist-critic review.
- Robustness plan ordering matters: most threatening to least threatening. The strategist-critic checks this.
- The pseudo-code in the memo must be precise enough for the coder to implement without ambiguity. "Run a regression" is not pseudo-code.
- Structural estimation strategies need explicit identification arguments -- "estimate by MLE" is not identification.

## Pre-Analysis Plans

- A pre-analysis plan draft can expose unresolved design choices. Registration requires confirmed assumptions/specifications and explicit authorization; an approved existing strategy need not be reapproved.
- Every ASSUMED item in a PAP must be flagged with `[ASSUMED]`. A registered PAP with unchecked assumptions is worse than no PAP.
- Power calculations require stated assumptions. Always show sensitivity (how MDE changes with N, attrition, ICC).
- Subgroup analyses must be theory-driven. "We'll look at all subgroups" is exactly what pre-registration prevents.

## Theory Mode

- Theory mode (`/strategize theory`) dispatches the theorist agent, not the strategist. Different workflow, different output.
- For a result supporting an empirical strategy, check the link to the stated design. A standalone theorem needs its own assumptions and claim.
- Notation must match the paper's existing conventions. The theorist-critic checks INV-7 (notation consistency).
- "Standard regularity conditions" is never acceptable. State every assumption.

## Common Referee Objections

- "Why not just do [other design]?" -- the decision record should address this.
- "Your instrument is invalid because [channel]" -- exclusion restriction arguments must be institutional, not just statistical.
- "Parallel trends could fail because [reason]" -- the robustness plan should include a pre-committed response.
- "Your structural model is too simple" -- justify scope explicitly, don't just defend the model.
