# Discover

Launch the Discovery phase of research. Routes to the appropriate agents based on the mode specified.

**Input:** `$ARGUMENTS` — a mode keyword followed by a topic or query.

---

Use the requested scope and supplied facts. For full discovery, complete the requested reports and independent reviews. A focused lookup or interview does not automatically launch other modes. Record each material gap with its consequences and continue independent checks. Use `framework/rules/permissions.md` for report locations and legacy equivalents.

## Modes

### Default (no mode specified)
Infer the mode from the request: literature search, data discovery, ideation, or an explicitly requested interview. If research intent is materially unclear, ask a focused question and continue independent discovery. Do not force an interview when the task is already specified.

### `/discover interview [topic]` — Research Interview
Conduct the requested interview directly. Use `templates/interview-flow.md` to cover the researcher's motivation, question, setting, evidence, expectations and contribution. Reuse answers already supplied. Ask one or two relevant questions at a time through the active host and wait for answers to dependent questions. Respect an explicit full interview without imposing an exchange count.

**Research specification** — use `templates/research-spec.md` at `quality_reports/research_spec_[topic].md`. Distinguish hypotheses from established findings. Record unresolved choices and any limits on feasibility. Produce the following additional records when in scope.

**Domain profile** → `framework/references/domain-profile.md` (if still template)
Fill in field, target journals, common data sources, identification strategies, field conventions, seminal references, and referee concerns based on the interview.

**Decision record** → `quality_reports/decisions/discovery_[topic].md`
Document the decision and the evidence behind it. Include only choices and alternatives actually considered.
- **Decision:** The research question chosen
- **Alternatives:** Other angles, framings, or questions that came up during the interview
- **Why rejected:** For each alternative, why this framing was preferred (scope, data availability, novelty, feasibility)
- **Key assumptions:** What must hold for this question to be answerable
- **What would invalidate:** What would force a pivot (e.g., "if the policy change turns out to have been anticipated")

### `/discover lit [topic]` — Literature Review
Search and synthesize academic literature.

**Agents:** Librarian (collector) → librarian-critic (reviewer)
**Output:** Annotated bibliography, BibTeX entries, frontier map and positioning

Workflow:
1. Read `framework/references/domain-profile.md` for field journals and seminal references
2. Check `reference/papers/` for already-stored PDFs (named `<bibkey>.pdf`) and `reference/VERIFICATION.md` for what is already verified
3. Run `python3 scripts/project_layout.py show` and inspect the configured bibliography for existing papers. The discovery export `references.bib` is separate. Preserve the project bibliography unless merging entries is in scope.
4. Dispatch Librarian to search:
   - Top-5 journals (AER, Econometrica, QJE, JPE, REStud)
   - Field journals from domain-profile.md
   - NBER/SSRN/IZA working papers
   - **Citation chains** — forward and backward citation tracking from key papers. Follow: (a) backward citations (what do the key papers cite?), and (b) forward citations (who cites the key papers?). This is often the most productive search vector.
5. Assign **proximity** using the number and category in `framework/rules/reference.md` (1 — Direct competitor through 5 — Tangential). Apply CORE verification to direct competitors, closely related papers and any relied-upon method, result or estimate. Preserve original legacy scores and labels. Interpret a number only if its convention is known.
6. Save the full literature deliverable under `quality_reports/literature/{project}/`. Use `templates/lit-review-entry.md` for each paper in `annotated_bibliography.md`. Include the references, frontier map and positioning listed in the registry.
7. Give the librarian-critic the actual files and scope. Inspect coverage, gaps, recency and citations. Record the independent review in `literature_review.md` alongside the bibliography. Follow `framework/rules/agents.md` for targeted follow-up and rechecks.
8. Only when requested or part of the deliverable, run `python3 scripts/generate_html_report.py literature PATH_TO_ANNOTATED_BIBLIOGRAPHY` or `python3 scripts/generate_dashboard.py` as applicable. Use the actual printed path, which may be a separate preview. Open it only when in scope. Treat previews as summaries. Use the annotation and `reference/VERIFICATION.md` to establish actual verification.

**Unverified citations:** If you cannot verify a citation, mark the BibTeX entry with `% UNVERIFIED`. Do NOT fabricate or guess citation details. Note when working papers have been published — cite the published version.

### `/discover data [requirements]` — Data Discovery
Find and assess datasets for the research question.

**Step 0 — Intake.** Use the request and registered sources to distinguish data in hand, discovery needed or both. Ask only when the answer changes the next action. Follow `framework/rules/data-sourcing.md`.

**Step 0b — Mirror first:** check actual configuration and read access. Match available mirror data against project needs before an external search. Report an inaccessible mirror as unverified coverage. Mirror-met needs are registered in `data/SOURCES.md` (origin=mirror). To request additions, use the active host adapter to find a confirmed reachable maintaining agent and send an authorized request with dataset, variables, period, and format. When contact is unavailable or unauthorized, record a local request in `quality_reports/data_requests.md` only if that record is in scope. The mirror is read-only — never write into it. (Agent messaging runs in the main session, not inside the Explorer subagent.)

**Agents:** Explorer (finder) → explorer-critic (assessor)
**Output:** Ranked data sources with feasibility grades

Workflow:
1. Read research spec and strategy memo if they exist
2. Read `framework/references/domain-profile.md` for common data sources in the field
3. Understand what variables are needed: treatment, outcome, controls, time period, geography
4. For unmet needs, dispatch Explorer to search relevant source categories.
   - Public microdata (CPS, ACS, NHIS, MEPS, etc.)
   - Administrative data (Medicare claims, tax records, court records)
   - Survey data (RAND HRS, PSID, Add Health, NLSY)
   - International (World Bank, OECD, Eurostat)
   - Novel/alternative (satellite imagery, web scraping, proprietary)
5. For each dataset found, report:
   - Name, provider, access level (public/restricted)
   - Key variables available
   - Coverage (time period, geography, sample size)
   - Feasibility and fit using `templates/data-assessment.md`, including limitations and unknowns
6. Save `quality_reports/data-assessment/{project}/data_sources.md` and relevant supporting files per the registry. Include the five source questions in the assessment.
7. Give the explorer-critic the actual files to check independently under `framework/skills/review/templates/data-review-6-categories.md`. Save `data_review.md` alongside the assessment.

**Rejected datasets:** Include a rejection table:

| Dataset | Reason for Rejection | Deal-breaker? |
|---------|---------------------|---------------|
| [Name]  | [explorer-critic's finding] | [Yes/No] |

### `/discover ideate [topic]` — Research Ideation
Generate structured research questions and hypotheses from a topic or dataset.

**Agents:** Direct generation (no agent dispatch)
**Output:** Research questions with empirical strategies

Generate:
1. 3-5 research questions with clear hypotheses
2. For each: potential identification strategy, data requirements, expected contribution
3. Rank by feasibility and novelty
4. Save to `quality_reports/research_ideas_[topic].md`

---

## Bundled Resources

| Resource | Path | What It Contains |
|----------|------|-----------------|
| Research spec | `framework/skills/discover/templates/research-spec.md` | 8-section research specification output format |
| Interview flow | `framework/skills/discover/templates/interview-flow.md` | 6-category conversational structure for interview mode |
| Lit review entry | `framework/skills/discover/templates/lit-review-entry.md` | Per-paper annotation format with proximity scoring |
| Data assessment | `framework/skills/discover/templates/data-assessment.md` | Data source evaluation with 5-point critique and feasibility grades |
| Research ideas | `framework/skills/discover/templates/research-ideas.md` | Ideation output format with feasibility/novelty ranking |
| PDF processing | `framework/skills/discover/references/pdf-processing.md` | Safe workflow for reading reference papers |
| Gotchas | `framework/skills/discover/gotchas.md` | Known failure points and edge cases |

---

## Principles

- **Interview style:** Be curious, not prescriptive. Draw out the researcher's thinking.
- **Literature honesty:** Never fabricate citations. Mark unverified as `% UNVERIFIED`.
- **Proximity scoring** follows the named categories and legacy handling in `framework/rules/reference.md`.
- **Citation chains:** Forward and backward citation tracking is an explicit search vector — do not skip it.
- **Effect sizes matter:** Report magnitudes, not just signs. Note identification strategy for every paper.
- In a data report, distinguish feasibility, measured coverage and research fit. Missing evidence stays unknown.
- **Domain-profile aware:** Always read `framework/references/domain-profile.md` first for field calibration.
- Full literature and data reports require the independent critics in the registry. Report any unavailable review as pending.
