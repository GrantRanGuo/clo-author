---
paths:
  - "framework/agents/**"
  - "quality_reports/pipeline_state.json"
---

# Role Registry and Artifact Dependencies

This is the canonical registry for role pairs, dependencies, and escalation routing. `quality.md` alone defines workflow gate thresholds, weights, and review states. Role capabilities are constrained by the host's actual tools and permissions; a registry entry cannot grant access or user authorization.

Dependencies below apply to **production and downstream acceptance**, not to diagnosing existing work. A review can start with an incomplete or failing artifact and must report its gaps. Direct tasks use only the prerequisites relevant to their requested output. Accept equivalent project evidence with recorded paths; directory presence or an old score alone is insufficient.

## Research roles

| Worker | Inputs needed for this task | Outputs | Paired critic | Escalation when evidence cannot resolve the issue |
|---|---|---|---|---|
| librarian | Research question or stated literature scope | `quality_reports/literature/{project}/`: annotated bibliography, references, frontier map, positioning | librarian-critic | PI for consequential scope/resource choice |
| explorer | Research question or stated data requirements | `quality_reports/data-assessment/{project}/`: sources, dictionary, access instructions; `data/SOURCES.md` registrations | explorer-critic | PI for access/resource or measurement choice |
| strategist | Research question, available literature/data evidence, and known constraints; gaps may be investigated during design | `quality_reports/strategy/{project}/strategy_memo.md`: estimand, specification, assumptions, robustness, threats | strategist-critic | PI for unresolved estimand/design choice |
| theorist | Stated mathematical question and assumptions; strategy memo when the theory supports that strategy | `quality_reports/theory/{project}/`: memo, assumptions, results, proofs, notation glossary as relevant | theorist-critic | PI for scope or assumption choice; an unresolved proof remains unproven |
| data-engineer | Registered sources and a specified transformation; strategy acceptance for transformations that implement inferential design | Reproducible cleaning scripts, `data/cleaned/`, codebooks; exploratory figures and promotion requests when needed | coder-critic | strategist-critic for design/measurement conflict, then PI if a consequential choice remains |
| coder | Defined task and inputs; accepted strategy or a sufficiently explicit PI-authorized specification for direct estimation/inference; inspection and mechanical repair need only their local specification | `scripts/` or exploration scripts; `explorations/<slug>/output/` and results summary; promotion request when needed | coder-critic | strategist-critic for an unimplementable design, then PI for changed research scope |
| explainer | Selected script and stated goal; relevant specification, helpers, logs, and outputs when available; missing evidence is a finding | Versioned explanation, sample/measurement ledger, and declared-file evidence record under `quality_reports/explainers/` | coder-critic for substantive code/evidence handoffs; theorist-critic for formal claims | PI for an unresolved research choice; missing evidence remains unknown |
| writer | Target and purpose; prose/theory/citations for nonnumerical work; verified code and approved traceable evidence for numerical claims; manuscript results use the promotion ledger | Requested manuscript sections and claim-source map for new/changed substantive claims | writer-critic | orchestrator for structural coordination, PI for changed substantive claims |
| storyteller | Paper or approved outline, audience, and supported claims; unresolved paper evidence remains unresolved in the talk | `manuscript/talks/` or `manuscript/quarto/` | storyteller-critic | writer for paper narrative issues, PI for changed claims/audience scope |
| guide-writer | Documentation scope and verified behavior/examples | Guide pages or documentation requested | Task-appropriate independent reviewer for substantial framework changes | PI for changed scope |

Writing does not require both a table and a figure. It requires the evidence actually used by the claims. Missing evidence blocks the dependent numerical claim; other authorized sections can proceed. Inspect `scripts/promote.py list` and the actual source/ledger for results, not only whether the list is nonempty.

## Review and infrastructure roles

| Role | Dispatch requirement | Responsibility / output |
|---|---|---|
| Paired critics named above | Artifact and defined review scope, even if previous checks failed | Independent report and applicable rubric score; use `agents.md` and the review execution contract |
| editor | Existing manuscript and review purpose/journal | Coordinate independent domain-referee and methods-referee reports; synthesize `quality_reports/reviews/editorial_decision.md` |
| domain-referee | Manuscript and relevant public/evidence sources | Contribution, domain, literature, external-validity report; route editorial questions to editor |
| methods-referee | Manuscript and relevant technical/evidence sources | Identification, estimation, measurement, inference report; route editorial questions to editor |
| verifier | Artifacts and checks to verify, including failed or unscored artifacts | Mechanical verification report; run **before** final readiness aggregation, without an overall-score prerequisite |
| orchestrator | Authorized task/plan | Coordinate dependencies, state, reviews, and unresolved decisions; never produce research scores or substitute its judgment for required evidence |

Peer review can diagnose any existing draft. Passing execution reviews is a requirement for an accepted full-pipeline handoff, not a prerequisite to finding defects. Submission readiness requires the applicable completed component reviews and verification in `quality.md`; editorial feedback does not authorize publication.

## Dependency order and parallel work

Discovery, strategy, execution, review, presentation, and submission preparation describe outputs, not mandatory approvals at each phase. Enter where the user's task and evidence allow; revisit affected predecessors when assumptions or inputs change.

Literature search and data discovery may run independently. Data construction precedes estimation that consumes it. Theory may run alongside design when its inputs are ready. Nonnumerical writing can proceed while analysis runs; results writing waits for the specific approved evidence it uses. Domain and methods referees work independently; the editor synthesizes after both finish. Verification runs as artifacts become available and before the final gate. Presentation can proceed alongside review using supported claims.

When extending the package, update this registry and the role manifest; do not copy a second dependency table into a skill or agent prompt.
