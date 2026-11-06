# Review

Review a manuscript, code, data assessment, literature review, strategy, theory, or talk. Resolve roles and tools through the active host adapter. Read `references/review-contract.md` for execution modes, isolation, permitted verification, and completeness; use `framework/rules/permissions.md` for dependencies and `framework/rules/quality.md` for readiness gates.

**Input:** `$ARGUMENTS` — target path plus optional mode. Infer an unambiguous target from the request; ask only when target or scope cannot be determined. A requested review is comprehensive within that scope unless the user asks for triage, a spot check, or remediation.

Execution flags are `--comprehensive` (all applicable checks, the default), `--triage` (the requested decisive check or spot check), and `--remediation` (independent verification against the prior report). Combine one execution flag with the artifact-specific routing flags below. Natural-language requests for the same scope have the same effect.

## Routing

| Request or artifact | Review |
|---|---|
| Manuscript source or manuscript prose (`.tex` / `.md`) | Applicable manuscript, strategy, and theory reviews plus verification; select only relevant roles from the dependency registry |
| Documentation or package infrastructure | Task-appropriate independent review of content, links, behavior, and affected checks; no unrelated research prerequisites |
| `.R`, `.py`, `.do`, `.jl`, or `--code` | Coder-critic; standalone code categories unless research alignment is in scope |
| Strategy memo or `--methods` | Strategist-critic, all four applicable phases |
| Formal result or `--theory` | Theorist-critic, all four applicable phases |
| `--proofread` | Writer-critic, targeted prose/format/notation checks |
| Talk | Storyteller-critic and applicable compile/render checks |
| Literature or data assessment | Librarian-critic or explorer-critic |
| `--peer [journal]` | Editor, domain-referee, and methods-referee workflow below |
| `--stress [journal]` | Peer workflow with explicitly adversarial dispositions |
| `--peer --r2 [journal]` | Labeled remediation round using prior reports |
| `--replicate [language]` | Coder produces an independent implementation; coder-critic checks numerical agreement |

`--all` means every applicable check for the named artifact and requested scope, not every research component. A Markdown extension alone does not make a file a manuscript. An explicit full-manuscript audit remains comprehensive.

Flags refine the target; they do not authorize unrelated production edits. A review request produces reports. An already-authorized review-and-repair task may continue through the creator's fixes without asking for the same approval again; the critic remains separate from those edits.

## Comprehensive Review

Prepare a packet containing the artifact and necessary evidence, applicable paper type and scope, and relevant rubric. For blind review, exclude creator judgments and prior verdicts and use isolated context when available; otherwise disclose the independence limit. Dispatch the applicable critics and verifier according to `permissions.md`.

Reviewers complete every applicable category or phase, recording evidence and pending dependencies even after a fatal finding. A missing input does not make the affected check N/A. Final gate calculation follows actual verification and required reviews under `quality.md`; no provisional aggregate may hide an unperformed required check.

## Peer Review

### 1. Editor Assessment

Give the editor the manuscript, submission stage, target journal, and relevant journal profile. The editor evaluates contribution, methods, and fit and verifies novelty claims against sources. It records a desk assessment and assigns referee dispositions and pet peeves using `templates/disposition-pool.md`.

An explicit desk-triage or journal-simulation request may end at desk rejection, with the remaining scope clearly unreviewed. For a requested full peer audit, a desk concern leads the report but does not cancel the requested referee checks.

### 2. Independent Referee Reports

Dispatch domain-referee and methods-referee with the manuscript, necessary source evidence, journal calibration, and their assigned dispositions. Dispositions shape emphasis, not evidence standards or arbitrary deductions. Neither referee sees the other's report or the editor's preliminary verdict before submitting its own assessment. Label any inherited-context limitation.

Each major concern must state the evidence or analysis that would resolve it ("What would change my mind"). Use `templates/referee-report-template.md`; retain separate findings on contribution, methods, and execution.

### 3. Editorial Decision

Give the editor the completed reports. It distinguishes fatal, addressable, and taste concerns, resolves disagreements with reasons, and produces an editorial decision plus prioritized revision requests. Editorial judgment does not substitute for missing verification or authorize submission.

Save dated desk, domain-referee, methods-referee, and editorial-decision reports in `quality_reports/reviews/`. Include assignments and actual coverage so a later round is reproducible.

### Remediation Round (`--peer --r2`)

Read the prior reports, decision, and revised artifacts. Reuse the same dispositions where available and label the round remediation. Each referee independently verifies whether each concern is resolved, partly resolved, or unresolved, and checks directly affected regressions. A prior assurance or change log is not proof of a fix. Report new evidence-based concerns separately. Use the journal/requested round policy rather than inventing a fixed deadline or automatic rejection.

### Stress Test (`--stress`)

Use the peer workflow with the demanding dispositions specified by the request or journal pool. Require evidence for criticism. A favorable stress test is advisory evidence; it does not establish release readiness by itself.

## Code Review

Identify the languages and paper type. Standalone code review covers applicable categories 5-16 in `templates/code-review-16-categories.md`; a request for strategy/estimand alignment also includes categories 1-4 and their source evidence. The template's numbering is authoritative.

Run available advisory mechanical lint when it applies, but do not treat it as independent verification or silently omit those checks from the critic. Inspect side effects before executing scripts. Recompute in an isolated temporary workspace using available tools; never overwrite production outputs or protected inputs to review them. Check code and numerical output, with execution limits explicit.

Use `framework/rules/language-policy.md`: Python preparation, Stata estimation, optional R fetching/figures or cross-checks, and Julia only when requested. Check reproducibility in the actual language; do not demand RDS files, R seeds, or R package conventions from Python or Stata.

Save `quality_reports/[target]_code_review.md` with source locations, observed results, and category coverage. A deterministic script needs no seed; a stochastic one needs the applicable language's reproducibility controls. Distinguish consequential numerical failures from cosmetic issues.

## Methods and Theory Audits

For `--methods`, use `templates/causal-audit-4-phases.md`: identify claims, evaluate the relevant design or measurement model, check inference/implementation, then completeness and citations. For `--theory`, use `templates/theory-review-4-phases.md`: identify claims, verify proof validity, assess assumptions/statements, then citations/linkage.

A critical finding prevents approval but does not end a comprehensive audit. Continue independent later checks, mark genuinely dependent checks pending, and mark only substantively inapplicable checks N/A. Use paper-type-specific checks: a descriptive paper does not need a causal design unless it makes causal claims.

## Proofreading

For LaTeX diagnostics, `framework/skills/coherence/workflow.md` describes the optional `scripts/paper_coherence.py` and `scripts/style_metrics.py` helpers. Use the requested manuscript layout and scope; report incomplete coverage and inspect each candidate in context. These counts and source checks do not replace compilation, claim-source verification, independent review, or the rubric, and their exit codes are not readiness gates. Markdown reviews do not require LaTeX diagnostics.

For `--proofread`, the writer-critic runs applicable manuscript categories 4, 5, 6, and 8; compare voice only against an available calibrated target or an explicit requirement. Flag factual inconsistencies encountered, while distinguishing proofreading from a full claims-evidence review. Scope compile checks to the affected artifact and report unavailable dependencies.

## Cross-Language Replication

An explicit replication request authorizes a separate implementation in the requested language, within the agreed output location. Give the Coder the source specification and raw evidence, and keep the critic independent of production edits. Compare estimates, samples, missingness, units, and uncertainty measures using the project's documented tolerances. Stata remains the primary estimation source unless the user explicitly changes that policy. Missing runtimes or incomplete runs leave the comparison pending. Save the new implementation and comparison report without replacing the original pipeline.

## Verification and Reports

Verification is task-specific: affected LaTeX must compile with resolved required citations/assets, executed code must create the expected outputs, and replication packages must reproduce their declared outputs in order. Distinguish static inspection, actual execution, and checks not performed. Inspect current evidence before assigning the status defined in `quality.md`.

Save the requested reports first. Generate an HTML counterpart or refresh the dashboard only when requested or part of the authorized deliverable; it is not a prerequisite to completing a review. Existing `scripts/generate_html_report.py` supports peer-review, code-audit, and strategy-review report types.

## Resources

Load only the checklist for the selected artifact:

- `templates/manuscript-review-8-categories.md`, `templates/code-review-16-categories.md`, `templates/talk-review-6-categories.md`
- `templates/causal-audit-4-phases.md`, `templates/theory-review-4-phases.md`
- `templates/literature-review-6-categories.md`, `templates/data-review-6-categories.md`
- `templates/disposition-pool.md`, `templates/referee-report-template.md` for peer review
- `config/scoring-rubrics.md` for relevant deduction/severity rules; workflow thresholds remain in `framework/rules/quality.md`

Use `gotchas.md` only for a matching failure. Preserve detailed coverage when the user asks for it; concise presentation is not permission to abbreviate an audit.
