# Coding Standards: Stata

These standards apply to all Stata code produced by the Coder agent. Do-files are executed through the Stata MCP (`stata_do`); logs are read with `read_log`. The coder-critic enforces these rules.

---

## 1. Runtime and Execution

- **Stata 17+**; state `version 17` at the top of every do-file
- The **do-file is the minimum unit** — write the complete `.do`, run it via `stata_do`, read the log. No interactive command sequences.
- Community packages (`reghdfe`, `estout`, `ftools`, …) are **dependencies, not installations**: list them in the header comment; never `ssc install` inside a pipeline do-file (INV-19). One separate `scripts/stata/setup_ado.do` may install them, run once, manually.

## 2. Script Structure

Every do-file, in order:
1. Header comment: purpose, inputs, outputs, dependencies
2. `version 17`, `clear all`, `set more off`, `set varabbrev off`
3. `set seed <n>` — once, only if anything stochastic (INV-14)
4. Path locals relative to project root (do-files are run from project root; **never `cd`**, never absolute paths — INV-16/19)
5. Load data → analysis → export
6. `log close` if a log was opened

```stata
local slug   "main-analysis"
local out    "explorations/`slug'/output"
use "data/cleaned/analysis_panel.dta", clear
```

## 3. Estimation Discipline

- `reghdfe` for FE models (`absorb()`, `vce(cluster …)` matching treatment assignment); `ivreghdfe` for IV — always report first-stage F
- Staggered DiD: `csdid` / `eventstudyinteract` / `did_imputation` — never naive TWFE unless the strategy memo justifies it
- RDD: `rdrobust` with MSE-optimal bandwidth + density test
- Store results with `eststo`; never retype numbers

## 4. Output (INV-13 / INV-18)

- Tables: `esttab` with `booktabs nofloat nonotes nomtitles nonumbers` → complete bare `tabular` only, no `\begin{table}`, no notes — to `explorations/<slug>/output/tables/*.tex`
- Estimates for downstream use: `estimates save` or `putexcel`/`export delimited` to `output/objects/`
- Logs: `log using "explorations/<slug>/output/logs/<script>.log", replace text`
- Figures belong to R/ggplot2 (or Python) per the language policy; if a Stata graph is unavoidable, `graph export .pdf` to `output/figures/`, no in-graph titles (INV-12)

## 5. Prohibited

| Pattern | Use instead |
|---|---|
| `cd` anywhere | paths relative to project root |
| `ssc install` in pipeline scripts | header dependency list + `setup_ado.do` |
| absolute paths (`C:\`, `/Users/…`) | `local`s from project root |
| retyping coefficients into text/tables | `eststo`/`esttab`, `estimates save` |
| `preserve`/`restore` spanning half the script | build separate frames or temp files |
| unlogged runs of estimation scripts | `log using … , replace text` |

## 6. Cross-Language Handoff

- Python → Stata: `df.to_stata("data/cleaned/x.dta", write_index=False)`; value labels documented in `data/docs/`
- Stata → R/Python: `save` `.dta` (read with `haven`/`pandas.read_stata`) or `export delimited`
- Variable names: lower_snake_case everywhere; the paper-to-code naming map covers all three languages

For a complete `tabular`, omit `fragment`: esttab uses that option to suppress opening/closing specifications. `nofloat nonotes` removes the float and automatically generated notes. Confirm the actual exported file. See the [esttab help](https://raw.githubusercontent.com/benjann/estout/master/esttab.hlp).
