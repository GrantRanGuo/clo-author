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

For manuscript or talk evidence checks, include the relevant claim IDs, source records and appearance locations. In blind packets, withhold creator findings, previous review notes and verdicts. Leave the original map unchanged.

Reviewers complete every applicable category or phase, recording evidence and pending dependencies even after a fatal finding. A missing input does not make the affected check N/A. Final gate calculation follows actual verification and required reviews under `quality.md`; no provisional aggregate may hide an unperformed required check.

## Peer Review

### 1. Editor Assessment

Give the editor the manuscript, submission stage, target journal, and relevant journal profile. The editor evaluates contribution, methods, and fit and verifies novelty claims against sources. It records a desk assessment and assigns referee dispositions and pet peeves using `templates/disposition-pool.md`.

An explicit desk-triage or journal-simulation request may end at desk rejection, with the remaining scope clearly unreviewed. For a requested full peer audit, a desk concern leads the report but does not cancel the requested referee checks.

### 2. Independent Referee Reports

Dispatch domain-referee and methods-referee separately with the manuscript, source evidence, journal, individual assignment and `templates/peer-review-v1.md`. Supply the same paper title, exact artifact and revision identifier (including round), paper type and distinct new destinations. Resolve paper-type uncertainty from the evidence. Dispositions shape emphasis only. Withhold current reports and the desk verdict from both referee packets. Claim blindness only for genuinely isolated contexts. Label inherited context and remediation explicitly.

Each referee reads the sources directly, judges the five named dimensions with evidence, gives a recommendation and explains what would resolve every major concern. Preserve each referee's caveats, checks, blockers and missing evidence. Each role saves only its own report. If saving is unavailable, obtain the full original Markdown as returned, record the save as pending and respect any denial. A missing reviewer cannot be replaced by a score or the coordinator.

### 3. Coordinator calculation and handoff

After both returns, check their identity, coverage and completeness. Run the read-only calculation once for the pair from the project root when permitted. Substitute the exact shared identifier, paper type and actual paths.

```sh
python3 -B -m framework.referee_handoff --revision 'manuscript/main.tex @ R17' --paper-type reduced-form --domain quality_reports/reviews/domain_referee.md --methods quality_reports/reviews/methods_referee.md
```

For one unsaved report use `-` for that role and supply its entire unchanged return via standard input as data. Never interpolate report contents into executable code or shell commands. If exact transfer or calculation is unavailable or denied, mark numerical validation pending. Preserve the reports, continue independent qualitative work and never invent a score. No extra report file or permission change is needed.

Read the structured result even on exit 1, which means at least one score is withheld. Exit 0 can still carry warnings. `checks_complete` reflects the supplied report fields. Verify actual coverage and independence separately. A completed review with a documented blocker can have `checks_complete` true and a failed calculation state.

Show the editor and user each role's original recommendation, source, revision, save status, calculation state, usable `score`, warnings and reconciliation requirement. `calculated_score` is diagnostic only. Preserve reported and calculated values on a discrepancy. An unambiguous correction within the same band carries a warning. Ambiguity or a consequential change requires reconciliation with the original referee before using a score. Preserve the original and use a distinct corrected report, then recheck the pair. Never average, rescore or substitute one reviewer for the other.

### 4. Editorial Decision

Give the editor the exact paths for direct reading of both originals and the calculation results separately. For an unsaved review, transmit its full verbatim return and the pending save status. Never present a paraphrase as a complete report. If an original is unavailable, truncated, stale, incomplete or for another revision, keep synthesis pending. Use the returned SHA-256 digests to identify the checked copies. Recheck any change after calculation. A score alone cannot establish completeness.

Only the editor issues a reasoned decision after reading both complete current reviews. An unavailable or withheld number alone does not prevent qualitative judgment. The editor preserves material caveats, explains disagreements and prioritizes fatal, addressable and taste concerns. Editorial judgment cannot clear pending checks, authorize submission or override a blocker.

Use `quality_reports/reviews/` with `desk_review.md`, `domain_referee.md`, `methods_referee.md` and `editorial_decision.md` for new work. Preserve earlier files with distinct names on later rounds. Record actual sources, date, assignments, artifact revision and coverage.

### Remediation Round (`--peer --r2`)

Skip the desk step. Read the prior decision. Give each referee their own prior report, relevant decision requests and revised evidence. Reuse dispositions where available. Have each referee verify fixes and affected regressions independently, label the review `Remediation` and add the `R&R Mode Addendum`. A change log alone cannot establish resolution. Repeat the same calculation with `--remediation` and hand off only the current revision for scoring. Prior scores are historical. Use the journal or requested round policy.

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

Save the requested reports first. Generate an HTML counterpart or refresh the dashboard only when requested or part of the authorized deliverable; it is not a prerequisite to completing a review. Use the exact output path printed by `scripts/generate_html_report.py` or `scripts/generate_dashboard.py`. Open the result only when requested or part of the deliverable.

## Resources

Load only the checklist for the selected artifact:

- `templates/manuscript-review-8-categories.md`, `templates/code-review-16-categories.md`, `templates/talk-review-6-categories.md`
- `templates/causal-audit-4-phases.md`, `templates/theory-review-4-phases.md`
- `templates/literature-review-6-categories.md`, `templates/data-review-6-categories.md`
- `templates/disposition-pool.md`, `templates/peer-review-v1.md` for peer review
- `config/scoring-rubrics.md` for relevant deduction/severity rules; workflow thresholds remain in `framework/rules/quality.md`

Use `gotchas.md` only for a matching failure. Preserve detailed coverage when the user asks for it; concise presentation is not permission to abbreviate an audit.
