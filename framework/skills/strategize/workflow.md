# Strategize

Design a measurement or identification strategy, pre-analysis plan, or formal theory section by dispatching the appropriate creator (**Strategist** or **Theorist**) and its paired critic.

**Input:** `$ARGUMENTS` — mode keyword followed by research question or path to research spec.

---

Reuse the stated research question, design choices and available evidence. Identify material gaps once, explain their effect and continue independent work. Follow `framework/rules/permissions.md` for output locations and equivalent existing records. A request for a memo, PAP or proof alone does not authorize editing the paper, estimating results or registering a study.

## Modes

### `/strategize [question]` or `/strategize strategy [question]` — Research Strategy
Classify the claim first. For a descriptive question, start with `templates/design-checklists/descriptive.md`. Define the concept, unit, eligible and observed denominators, measurement error, coverage and validation. State the limits of generalization. For a causal claim, specify the counterfactual and use the relevant design checklist. For structural work, map model parameters to moments and assumptions. For mixed papers, review the claims separately.

**Agents:** Strategist → strategist-critic
**Output:** The requested strategy memo, including robustness and applicable validation or falsification tests.

Workflow:
1. Inspect relevant evidence, including `quality_reports/literature/{project}/annotated_bibliography.md` and `quality_reports/data-assessment/{project}/data_sources.md` or their recorded equivalents where available. Use `templates/pre-strategy-report.md` when a separate intake report is requested. Otherwise summarize the dependencies in the memo.
2. Use the domain profile where relevant. Label proposed assumptions and distinguish them from verified facts. Leave unsupported feasibility claims open.
3. Give the Strategist the scope and evidence. For a full memo, cover all five sections in `templates/strategy-memo.md`, including implementation steps, threats and responses. Save `quality_reports/strategy/{project}/strategy_memo.md`. Keep supporting material in the memo unless separate files are requested.
4. Dispatch strategist-critic to review through 4 phases:
   - Phase 1: Claim identification (target, measure or treatment contrast, population)
   - Phase 2: Core design validity (assumption checks, sanity checks)
   - Phase 3: Inference soundness (clustering, multiple testing)
   - Phase 4: Polish and completeness (robustness, citations)
5. If CRITICAL issues found, iterate (use the nonconvergence protocol in `framework/rules/agents.md`)
6. Record the independent assessment in `quality_reports/strategy/{project}/strategy_review.md`. Supply its actual path and the memo revision to the next reader.
7. Only for a requested HTML report or dashboard, run `python3 scripts/generate_html_report.py strategy-review PATH_TO_STRATEGY_REVIEW` or `python3 scripts/generate_dashboard.py` as applicable. Use the actual printed path. Open a browser only within scope.
8. For a decision record in scope, use `quality_reports/decisions/strategy_[topic].md`.
   Using `templates/decision-record.md`, record:
   - **Decision:** The chosen measurement or identification strategy and estimator
   - **Alternatives:** Other designs the Strategist considered (e.g., IV, RDD, SC, selection-on-observables)
   - **Why rejected:** For each, the specific reason (no valid instrument, insufficient density at cutoff, no clean donor pool, etc.)
   - **Key assumptions:** What must hold (parallel trends, exclusion restriction, continuity, etc.)
   - **What would invalidate:** Which evidence would undermine the claim and which diagnostics require further investigation

### `/strategize pap [spec]` — Pre-Analysis Plan
Draft a pre-analysis plan for the study and intended registry. Document what is already known and what is still prospective.

**Input:** `$ARGUMENTS` — path to research spec file, a topic, or `interactive` for guided interview.

- If `$ARGUMENTS` includes a file path: read it (research spec from `/discover interview`)
- If `$ARGUMENTS` includes `interactive`: conduct the guided PAP interview (see below)
- Otherwise use the supplied facts and label proposed assumptions as [ASSUMED].

**Agents:** Strategist in PAP mode and strategist-critic before downstream acceptance
**Output:** Pre-analysis plan document

#### Interactive PAP Interview (6-Question Guided Flow)

For `/strategize pap interactive`, cover the following topics conversationally. Reuse supplied answers and ask about unresolved items one at a time.

1. **What is the research question?**
2. **What is the study design?** (RCT / natural experiment / quasi-experimental / observational)
3. **What are the primary outcome variables?** (names, measurement, data source)
4. **How will you measure or identify the target?** (construction and coverage / assignment / identifying variation)
5. **What subgroup analyses are pre-specified?** (with justification for each)
6. **What multiple testing concerns exist?** (number of primary outcomes, family-wise error rate plan)

Draft from the available answers. Identify open choices and distinguish inapplicable questions from missing answers.

#### PAP Sections

Dispatch Strategist in PAP mode to produce all standard sections:

1. **Study overview** — research question, design, population, measure or treatment and comparison
2. **Outcomes** — primary, secondary, mechanism variables with measurement details
3. **Construction or estimating equations** — with defined notation and denominators
4. **Subgroup analyses** — rationale, date and prespecification status for each, if any
5. **Multiple testing** — for families of tests, define the error criterion and justify the method
6. **Precision or power** — sample size, uncertainty target or minimum detectable effect, assumptions and sensitivity
7. **Sample and exclusion rules** — inclusion criteria, attrition handling, outlier treatment
8. **Data and analysis** — sources, software, selection and any assignment mechanism
9. **Timeline** — data collection, analysis, registration dates
10. **Deviations log** — dated changes, reasons and consequences. Start empty only when there have been no changes.

#### Platform-Specific PAP Templates

Use the intended registry if eligible. If it is undecided, draft the scientific plan and identify material choices before filing. Record actual registration, intervention, data access and analysis dates, including prior knowledge of outcomes. Check the current form and journal policy. A draft does not authorize registration.

- **AEA RCT Registry** covers eligible social science randomized trials. Check the [registry guidelines](https://docs.socialscienceregistry.org/registration_guidelines) for required and conditional fields. Registration before intervention earns preregistered status. [AEA journal policy](https://www.aeaweb.org/journals/policies/rct-registry) permits later registration and requires field experiments to be registered before submission. Distinguish trial registration from the timing of a PAP attachment.
- **OSF Registries** can accommodate observational studies and nonrandomized natural experiments. [OSF guidance](https://help.osf.io/article/770-registrations) distinguishes prospective plans from later registrations. Disclose what was already observed or analyzed.
- **Historical records only.** [EGAP closed to new registrations on 15 October 2023](https://egap.org/registry/). Retain its template only to interpret older plans.

#### Observational Study PAP Adaptation

For descriptive work, prespecify construction, coverage, validation, precision and sensitivity. For observational or quasi-experimental work making a causal claim, adapt the PAP template as follows.

- **Identification strategy replaces randomization** — describe the source of exogenous variation
- **Comparison group replaces control group** — define who is compared to whom and why
- **Identification assumption discussion** — explicitly state and defend each assumption
- **Placebo and falsification tests** — state the predicted null, meaningful deviations and precision needed to assess them
- **Robustness to specification choices** — pre-commit to bandwidth, functional form, sample restrictions
- **Treatment of endogeneity concerns** — document known threats and planned diagnostics

#### ASSUMED Placeholder Safety

**CRITICAL: Flag every ASSUMED item clearly. The researcher must review and approve before registration.**

When drafting a PAP from a topic (without a full research spec or interactive interview), many details will be assumed. For each assumed item:

- Mark it with `[ASSUMED]` in bold
- Explain what was assumed and why
- Provide the most reasonable default but flag it for review

A registered PAP with unchecked assumptions is worse than no PAP. The final section of every PAP must include:

```markdown
## Pre-Registration Checklist

**Review every [ASSUMED] item before registering this plan.**

- [ ] [ASSUMED] Item 1 — [what was assumed]
- [ ] [ASSUMED] Item 2 — [what was assumed]

**Do not register until all items are reviewed and confirmed or corrected.**
```

#### Independent PAP review

A draft alone can be delivered with review pending. Have the strategist-critic independently check a substantive plan before downstream acceptance.
- Are identification assumptions clearly stated and defensible?
- Is the estimator choice appropriate for the design?
- Are power calculation assumptions reasonable? Show sensitivity.
- Are pre-specified subgroups justified (not fishing)?
- Are multiple testing corrections appropriate?
- Are any [ASSUMED] items potentially problematic if left uncorrected?

Save review to `quality_reports/pre_analysis_plan_[topic]_review.md`

Save PAP to `quality_reports/pre_analysis_plan_[topic].md`

---

### `/strategize theory [target]` — Formal Theory Section

Produce a formal theory section: assumptions, definitions, lemmas, theorems, and proofs.

**When to use:**
- Paper type is **theory-only** (formal claims, assumptions and proofs)
- Paper type is **econometric methods** (the method is the contribution)
- Paper type is **theory + empirics** (theoretical predictions are tested)
- Paper type is **structural** (identification of structural parameters needs formal argument)
- Paper type is **methodological reduced-form** (the design contributes a new estimator)

**Skip this mode** for applied papers that use off-the-shelf estimators — the strategist's memo is sufficient.

**Input:** `$ARGUMENTS` — research question, path to strategy memo, or path to existing paper/draft.

**Agents:** Theorist → theorist-critic
**Output:** The requested formal result, memo or theory section.

Workflow:
1. Identify the mathematical question, assumptions, target object and relevant notation from the request and available evidence. Use a strategy memo when the result supports that design. A direct theorem request can proceed without one. Record consequential uncertainties with the affected result. Supply a separate intake report only when requested.
2. Check relevant references, existing notation and the configured bibliography. Preserve unproved claims as open.
3. Dispatch **Theorist** for the requested output. For a full theory package, use `quality_reports/theory/{project}/` with `theory_memo.md`, `assumptions.tex`, `results.tex`, `proofs.tex` and `notation_glossary.md`. For a narrower deliverable produce only the requested material. Edit manuscript files only when that is part of the authorized task.
4. Dispatch **theorist-critic** to review through 4 sequential phases:
   - Phase 1: Claim identification (object, assumptions, target and estimator where applicable)
   - Phase 2: Proof validity (logical, measurability, expansions, identification, asymptotic distribution) — critical gaps block acceptance; comprehensive review continues independent remaining checks
   - Phase 3: Assumption minimality + statement calibration + notation consistency (INV-7)
   - Phase 4: Citation fidelity, exposition and any applicable empirical linkage
5. If CRITICAL issues found, iterate (use the nonconvergence protocol in `framework/rules/agents.md`). Escalate only unresolved consequential choices under that protocol.
6. Save the independent review to `quality_reports/theory/{project}/theory_review.md`.
7. For a decision record in scope, use `quality_reports/decisions/theory_[topic].md`.
   Record:
   - **Decision:** The theoretical objects proved (identification, asymptotic distribution, etc.)
   - **Assumptions:** Full list with interpretation
   - **What's open:** What the theory does NOT cover (caveats for the writer)
   - **Linkage:** Which empirical claims, if any, rely on each theorem

---

## Bundled Resources

### Templates
| File | Purpose |
|------|---------|
| `framework/skills/strategize/templates/pre-strategy-report.md` | Optional intake report for a requested record |
| `framework/skills/strategize/templates/strategy-memo.md` | Strategy memo output format (5 required sections) |
| `framework/skills/strategize/templates/robustness-plan.md` | Ordered robustness checklist template |
| `framework/skills/strategize/templates/theory-memo.md` | Theory section output format (assumptions, results, proofs) |
| `framework/skills/strategize/templates/decision-record.md` | Template for documenting strategy decisions with alternatives |

### Design Checklists
| File | Design |
|------|--------|
| `framework/skills/strategize/templates/design-checklists/did.md` | Difference-in-Differences (parallel trends, staggered, estimator selection) |
| `framework/skills/strategize/templates/design-checklists/iv.md` | Instrumental Variables (relevance, exclusion, monotonicity, LATE) |
| `framework/skills/strategize/templates/design-checklists/rdd.md` | Regression Discontinuity (bandwidth, manipulation, balance) |
| `framework/skills/strategize/templates/design-checklists/event-study.md` | Event Study (pre-trends, binning, heterogeneity-robust estimators) |
| `framework/skills/strategize/templates/design-checklists/structural.md` | Structural Estimation (model environment, identification, counterfactuals) |
| `framework/skills/strategize/templates/design-checklists/descriptive.md` | Descriptive/Measurement (construction, validation, decomposition) |

### PAP Templates
| File | Registry |
|------|----------|
| `framework/skills/strategize/templates/pap-templates/aea-rct.md` | Eligible randomized trials under current AEA requirements |
| `framework/skills/strategize/templates/pap-templates/osf.md` | OSF (flexible, good for observational studies) |
| `framework/skills/strategize/templates/pap-templates/egap.md` | EGAP historical reference only, closed to new registrations |

### References
| File | Purpose |
|------|---------|
| `framework/skills/strategize/references/pap-interview-flow.md` | 6-question guided interview for building a PAP interactively |

### Gotchas
| File | Purpose |
|------|---------|
| `framework/skills/strategize/gotchas.md` | Known failure points: design selection traps, memo pitfalls, PAP anti-patterns, theory-mode caveats |

---

## Principles

- **Strategist proposes, strategist-critic critiques.** Adversarial pairing catches design flaws early.
- **Theorist proves, theorist-critic checks the proof.** Proof validity gates acceptance and dependent claims; independent requested notation, citation, and exposition checks still proceed.
- **Strategy memo is the contract.** Once approved, the Coder implements it faithfully.
- **Catch problems before coding.** A flawed strategy caught now saves weeks of wasted analysis.
- **Multiple strategies are OK.** Present trade-offs and let the user choose.
- **Resolve nonconvergence.** Use `framework/rules/agents.md`: diagnose repeated failures, continue an evidence-backed authorized repair, and ask the PI only for a consequential unresolved choice.
- **Date the decisions.** Label a choice prospective only if made before seeing the relevant outcomes. Disclose any prior analysis and date later amendments.
- **Be honest about what's exploratory.** Label subgroups and secondary outcomes clearly.
- **Power calculations require assumptions.** State every assumption. Show sensitivity.
- **A PAP is a commitment device.** Make sure the researcher understands what they're committing to.
