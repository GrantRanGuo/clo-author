# CLAUDE.MD -- Empirical Economics Research with Claude Code

<!-- HOW TO USE: Replace [BRACKETED PLACEHOLDERS] with your project info.
     Customize Beamer environments for your talk preamble.
     Keep this file under ~150 lines — Claude loads it every session.
     See the guide at https://hugosantanna.github.io/clo-author/ for full documentation. -->

**Project:** [YOUR PROJECT NAME]
**Institution:** [YOUR INSTITUTION]
**Field:** [YOUR FIELD — Economics by default. Can be adapted to Finance, Accounting, Marketing, etc.]
**Branch:** main

---

## Core Principles

- **Plan first** -- enter plan mode before non-trivial tasks; save plans to `quality_reports/plans/`
- **Verify after** -- compile and confirm output at the end of every task
- **Single source of truth** -- Paper `main.tex` is authoritative; talks and supplements derive from it
- **Quality gates** -- weighted aggregate score; nothing ships below 80/100; see `quality.md`
- **Worker-critic pairs** -- every creator has a paired critic; critics never edit files
- **PI promotion gate** -- all output goes to `explorations/`; only the PI moves results into `manuscript/` via `/promote` (see `explorations.md`)
- **Auto-memory** -- corrections and preferences are saved automatically via Claude Code's built-in memory system

---

## Getting Started

1. Fill in the `[BRACKETED PLACEHOLDERS]` in this file
2. Run `/discover interview [topic]` to build your research specification
3. Or run `/new-project [topic]` for the full orchestrated pipeline

---

## Folder Structure

```
[YOUR-PROJECT]/
├── CLAUDE.MD                    # This file
├── .claude/                     # Rules, skills, agents, hooks
├── Bibliography_base.bib        # Centralized bibliography
├── manuscript/                  # Main LaTeX manuscript (source of truth)
│   ├── main.tex                 # Primary paper file
│   ├── sections/                # Section-level .tex files
│   ├── PROMOTIONS.md            # Ledger of PI-promoted tables/figures (copy + sha256)
│   ├── figures/                 # PROMOTED figures only (via /promote)
│   ├── tables/                  # PROMOTED tables only (via /promote)
│   ├── talks/                   # Beamer presentations
│   ├── quarto/                  # Quarto RevealJS presentations
│   ├── preambles/               # LaTeX headers / shared preamble
│   ├── supplementary/           # Online appendix and supplements
│   └── replication/             # Replication package for deposit
├── data/                        # Project data (see data-sourcing.md)
│   ├── SOURCES.md               # Provenance ledger — every input registered
│   ├── mirror/ -> [PI mirror]   # Read-only symlink to local data mirror
│   ├── raw/                     # Non-mirror originals — append-only, never edited
│   ├── cleaned/                 # ONLY editable data location (script-built)
│   └── docs/                    # Codebooks and data documentation
├── scripts/                     # Analysis code (R, Python, Julia)
├── quality_reports/             # Plans, session logs, reviews, scores
├── explorations/                # The record: ALL analysis output lives here (see explorations.md)
├── templates/                   # Session log, quality report templates
└── reference/                   # Source documents (see reference.md)
    ├── VERIFICATION.md          # Citation verification ledger
    ├── papers/                  # Cited literature: <bibkey>.pdf
    ├── slides/                  # Supporting slide decks
    └── own-work/                # PI's prior papers (style corpus)
```

---

## Commands

```bash
# Paper compilation (latexmk handles multi-pass + biber automatically)
cd manuscript && latexmk main.tex

# Talk compilation
cd manuscript/talks && latexmk talk.tex

# Clean auxiliary files
cd manuscript && latexmk -c
```

> **Note:** `manuscript/latexmkrc` configures XeLaTeX, TEXINPUTS, and BIBINPUTS.
> On Overleaf, set compiler to XeLaTeX via Menu > Compiler — Overleaf reads `latexmkrc` automatically.

---

## Analysis Languages

Assigned by task, not by project (see `language-policy.md`):
**Python** — data cleaning/preparation (primary). **Stata** — regressions, via the Stata MCP (`stata_do`). **R** — supplement: data fetching and ggplot2 figures when warranted. Deviations need one documented line of justification.

---

## Quality Thresholds

| Score | Gate | Applies To |
|-------|------|------------|
| 80 | Commit | Weighted aggregate (blocking) |
| 90 | PR | Weighted aggregate (blocking) |
| 95 | Submission | Aggregate + all components >= 80 |
| -- | Advisory | Talks (reported, non-blocking) |

See `quality.md` for weighted aggregation formula.

---

## Skills Quick Reference

| Command | What It Does |
|---------|-------------|
| `/new-project [topic]` | Full pipeline: idea → paper (orchestrated) |
| `/discover [mode] [topic]` | Discovery: interview, literature, data, ideation |
| `/strategize [mode] [question]` | Identification strategy, pre-analysis plan, or formal theory section (`theory` mode) |
| `/analyze [dataset]` | End-to-end data analysis → `explorations/<slug>/output/` + Promotion Request |
| `/promote [path\|revoke\|verify\|list]` | **PI only:** move a result into `manuscript/` (copy + sha256 ledger) |
| `/write [section]` | Draft paper sections + humanizer pass (`style-guide` mode extracts voice from prior papers) |
| `/review [file/--flag]` | Quality reviews (routes by target: paper, code, peer) |
| `/revise [report]` | R&R cycle: classify + route referee comments |
| `/talk [mode] [format]` | Create, audit, or compile Beamer presentations |
| `/submit [mode]` | Journal targeting → package → audit → final gate |
| `/tools [subcommand]` | Utilities: commit, compile, validate-bib, journal, etc. |
| `/checkpoint [--flag]` | Session handoff: memory + SESSION_REPORT + research journal (+ Obsidian if configured) |

---

<!-- CUSTOMIZE: Replace the example entries below with your own
     Beamer environments for talks. -->

## Beamer Custom Environments (Talks)

| Environment       | Effect        | Use Case       |
|-------------------|---------------|----------------|
| `[your-env]`      | [Description] | [When to use]  |

---

## Output Organization

<!-- Options: by-script (default) or by-purpose -->
Output organization: by-script

<!-- Applies inside explorations/<slug>/output/{figures,tables}/ and is preserved on promotion.
     by-script:  output/figures/main_regression/figure1.pdf  -> manuscript/figures/main_regression/figure1.pdf
     by-purpose: output/figures/estimation/coefplot_main.pdf -> manuscript/figures/estimation/coefplot_main.pdf -->

---

## Current Project State

| Component | File | Status | Description |
|-----------|------|--------|-------------|
| Paper | `manuscript/main.tex` | [draft/submitted/R&R] | [Brief description] |
| Data | `scripts/R/` | [complete/in-progress] | [Analysis description] |
| Replication | `manuscript/replication/` | [not started/ready] | [Deposit status] |
| Job Market Talk | `manuscript/talks/job_market_talk.tex` | -- | [Status] |
