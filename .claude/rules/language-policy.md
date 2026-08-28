---
paths:
  - "scripts/**"
  - "explorations/**"
---

# Language Policy: Python + Stata + R by Role

Languages are assigned by **task**, not by project. One pipeline may use all three. The coder-critic flags work done in the wrong language without a documented reason.

## The Assignment

| Task | Language | Tools |
|---|---|---|
| Data cleaning, preparation, merging, variable construction | **Python** (primary) | pandas/polars, `pathlib` |
| Regression / estimation | **Stata** (preferred) | `.do` files run via the **Stata MCP** (`stata_do`); `reghdfe`, `ivreghdfe`, `csdid`, `rdrobust` |
| Data fetching, when the source's R tooling is better | **R** (supplement) | `fredr`, `tidyquant`, WRDS, `haven` |
| Figures, when ggplot2 quality is needed | **R** (supplement) | `ggplot2` per figure-standards |
| Anything else (simulation, scraping, glue) | Python unless there is a reason | — |

Deviations are fine with one line of justification in the script header and the results summary (e.g. "estimation in R: `did2s` has no Stata port").

## Pipeline Layout

Numbering is global across languages — the number is the run order, the folder is the language:

```
scripts/
├── python/          # 01_setup.py, 03_clean_panel.py, functions/
├── R/               # 02_fetch_fred.R, 07_figures.R (only when R is warranted)
└── stata/           # 04_estimation.do, 05_robustness.do
```

`scripts/python/00_master.py` (or a documented run order in the results summary) states the full sequence, including which runner executes each step.

## Stata via MCP

- Write a complete `.do` file first (the do-file is the minimum unit — no interactive snippets), then execute with `stata_do`; inspect output with `read_log`.
- Standards: `.claude/references/coding-standards-stata.md`. Template: `analyze/templates/stata-script-structure.do`.
- Data handoff Python → Stata: write `.dta` via `pandas.DataFrame.to_stata()` (or parquet + `import delimited`/`gtools`); never retype values by hand.
- Tables: `esttab ... , fragment booktabs` → bare `tabular` to `explorations/<slug>/output/tables/` (INV-13/18 apply unchanged).

## Invariants Apply in Every Language

Seed once (`set seed`), packages/deps declared at top, relative paths from project root, no `cd`/`setwd()`/`os.chdir()`, no `ssc install`/`install.packages()`/`pip install` inside scripts (INV-14/15/16/19). All output to `explorations/<slug>/output/` (INV-18).
