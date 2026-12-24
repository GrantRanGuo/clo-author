---
paths:
  - "manuscript/**"
  - "explorations/**"
  - "scripts/**"
---

# Content Invariants

Manuscript and bibliography paths below illustrate the defaults; apply them to the configured paths in project-owned `project-layout.json` (`framework/project-layout.md`).

Apply the invariants relevant to the artifact being reviewed. Evidence integrity, raw-input protection, and explicit promotion authority are safeguards. Formatting conventions follow the explicit project/journal requirements under `CONTRACT.md`; report justified overrides rather than stopping unrelated work. Critics cite invariant numbers for applicable violations.

---

## Paper

**INV-1.** Every table has notes explaining key variables, sample, and data source — via `threeparttable` + `tablenotes` (traditional) or `talltblr` with `note{}` keys (tabularray).

**INV-2.** Every figure has a `\caption{}` with a note explaining what is shown, how to read it, and the data source.

**INV-3.** No `\hline` — use `\toprule`, `\midrule`, `\bottomrule` (booktabs). No vertical rules.

**INV-4.** Significance stars follow the journal profile. AEA journals: no stars, report standard errors and use confidence intervals. Default: stars with note defining thresholds.

**INV-5.** Follow the applicable abstract limit. Aim for 150 words or fewer when none is specified.

**INV-6.** Include JEL codes and keywords after the abstract by default, subject to project and journal requirements.

**INV-7.** Notation is consistent across all sections — the same symbol means the same thing everywhere. Different concepts get different symbols.

**INV-8.** Every causal claim has a corresponding identification section. No causal language in descriptive papers.

**INV-9.** Use the configured citation system and bibliography. The house default is `biblatex` with `biber`. A journal class using `natbib` and BibTeX is valid. Verify keys and rendered citations in either case.

**INV-10.** Follow the project class and package order for cross-references. The house preamble ends with `hyperref` followed by `cleveref`. Verify that references resolve.

**INV-11.** Numbers in text, tables and figures must agree exactly at the stated units and precision. Where displays differ, convert and round each once from the same verified source. Flag stale values and unresolved differences.

**INV-12.** No titles inside ggplot/matplotlib figures. Titles go in LaTeX `\caption{}`. Panel labels ("Panel A: ...") inside multi-panel figures are fine.

**INV-13.** Analysis scripts (R/Python/Julia/Stata — Stata via `esttab , booktabs nofloat nonotes`) export bare `tabular` environments — no `\begin{table}`, `\caption{}`, or notes. The paper's `main.tex` wraps them.

## Code

**INV-14.** Initialize the random generator explicitly at the analysis entry point when stochastic work is present (`set.seed`, `np.random.default_rng`, Stata `set seed`, or Julia RNG). Record deterministic substreams for parallel work; do not reseed inside estimation loops.

**INV-15.** All packages/libraries loaded at the top of the script, before any data loading or computation.

**INV-16.** No absolute paths. All paths relative to project root via `here()` (R), `pathlib.Path` (Python), `joinpath(@__DIR__, ...)` (Julia), or project-root locals (Stata).

**INV-17.** Avoid repeated allocation/copying of numerical arrays inside loops. Preallocate or vectorize where appropriate; ordinary Python list accumulation is allowed when it is the clear efficient operation.

**INV-18.** All computed output (tables, figures, objects) is written to `explorations/<slug>/output/…`, organized per the Output Organization setting in `PROJECT.md`. Nothing writes directly to `manuscript/tables/` or `manuscript/figures/` — see `explorations.md`.

**INV-19.** No prohibited functions: `setwd()` / `os.chdir()` / Stata `cd`, `rm(list = ls())` / `clear all` mid-script, `install.packages()` / `pip install` / `ssc install` in pipeline scripts, `attach()` / `detach()`.

## Talk

For a paper-based talk, use the manuscript as the source. When the PI explicitly requests a talk from an approved outline before a paper exists, use that outline and its verified supporting evidence. Identify that scope and leave any required paper comparison pending until the paper is available.

**INV-20.** Notation in the talk matches the source exactly, including symbols, subscripts and definitions.

**INV-21.** Trace every slide claim to that source. Keep unsupported results out of the deck. Project findings require the approved evidence and provenance used for manuscript claims.

## Traceability

**INV-22.** Every numerical claim in the manuscript has a claim-source entry (`quality_reports/claim_source_map_{project}.md`). Project findings trace to actual producing code, approved output, and the promoted artifact used in the paper. Numerical claims about cited research trace to the verified source and page/table; they do not require an invented project script.

For selected headline findings, link each appearance in the paper and any paper-based talk to one versioned source in the same map. Use the selection criteria and display checks in `framework/skills/write/templates/claim-source-map.md`. Maintain the ordinary entry for every other numerical claim.

## Promotion

**INV-23.** Every file in `manuscript/tables/` and `manuscript/figures/` has an active row in `manuscript/PROMOTIONS.md` whose SHA-256 matches the file (`python3 scripts/promote.py verify` passes).

**INV-24.** The PI explicitly authorizes promotion of a specific result. A coordinating assistant may execute that exact authorized operation through `/promote` and `scripts/promote.py`. Producers and critics may only propose manuscript candidates. Never copy results directly into `manuscript/tables/` or `manuscript/figures/` or manually edit `PROMOTIONS.md`. Preserve ledger hashes and native protections.

---

## How Agents Use This File

| Agent | Checks | Action on Violation |
|-------|--------|-------------------|
| **writer-critic** | INV-1 through INV-13, INV-22, INV-23 (numbers cited only from promoted files) | Deduct per scoring rubric |
| **coder-critic** | INV-13 through INV-19 (INV-18 violation = Critical), INV-24 | Deduct per scoring rubric |
| **storyteller-critic** | INV-20, INV-21 | Deduct per scoring rubric |
| **verifier** | INV-9, INV-10, INV-14, INV-15, INV-16, INV-19, INV-23, INV-24 | Fail demonstrated violations of applicable requirements. House preferences alone carry no penalty. |
| **Post-edit lint hook** | Selected machine-specific path patterns (partial INV-16) in Python, R, Julia and Stata, plus possible Stata overwrites under `data/raw` or `data/mirror` | Advisory warnings only. Reviewers check the full invariants. |
