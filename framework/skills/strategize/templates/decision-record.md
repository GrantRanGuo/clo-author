# Strategy Decision Record

**Purpose:** Document the identification strategy decision with alternatives considered and rationale. Saved to `quality_reports/decisions/`. Enables traceability and helps the writer explain design choices.

---

## Template

```markdown
# Strategy Decision Record: [Project Name]

**Date:** [YYYY-MM-DD]
**Decision type:** [measurement / identification-strategy / theory-approach / estimation-method]

---

## Decision

[What was decided -- one clear sentence]

Example: "We use a staggered difference-in-differences design with Callaway-Sant'Anna (2021) estimator, using never-treated units as the comparison group."

---

## Alternatives Considered

### Alternative 1: [Design Name]
- **Description:** [what it would look like]
- **Why rejected:** [specific reason -- e.g., "no valid instrument available," "insufficient density at cutoff," "no clean donor pool"]
- **What would make this viable:** [what data or variation would be needed]

### Alternative 2: [Design Name]
- **Description:** [what it would look like]
- **Why rejected:** [specific reason]
- **What would make this viable:** [what would be needed]

### Alternative 3: [Design Name]
- **Description:** [what it would look like]
- **Why rejected:** [specific reason]
- **What would make this viable:** [what would be needed]

---

## Rationale

[Why the chosen approach is best given the data, question, and institutional setting. 2-3 sentences.]

---

## Key Assumptions

| Assumption | Statement | Credibility | If violated |
|-----------|-----------|-------------|-------------|
| [A1] | [what must hold] | [why we believe it] | [what happens to results] |
| [A2] | [what must hold] | [why we believe it] | [what happens to results] |

---

## Diagnostics and limits on the claim

Record the concern, investigation, remaining uncertainty and response for each relevant case.

- If preperiod paths diverge, assess timing, composition and sensitivity to plausible counterfactual departures. A p-value alone does not determine validity.
- If instruments may be weak, assess rank and use appropriate weak-identification inference. Report uninformative sets honestly.
- If sorting or sparse support compromises a cutoff contrast, state the extra assumptions needed or narrow the claim.
- If missingness is selective, show coverage and bounds and distinguish the measured population from the target population.

---

## Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| [risk] | [low/med/high] | [low/med/high] | [what we do about it] |
```
