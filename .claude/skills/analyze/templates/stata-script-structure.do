* ==============================================================================
* [NN]_[script_name].do
* Purpose:      [one sentence]
* Project:      [Project Name]
* Inputs:       [data/cleaned/analysis_panel.dta]
* Outputs:      [explorations/<slug>/output/tables/reg_main.tex, .../objects/est_main.ster]
* Dependencies: reghdfe, estout, ftools for the example below, provisioned separately
* Run:          complete do-file via the available Stata MCP runner, from project root
* ==============================================================================

version 17
clear all
set more off
set varabbrev off
* set seed 12345        // once, only if stochastic (INV-14)

* --- Paths (relative to project root; never cd, never absolute -- INV-16/19) --
local slug "main-analysis"
local out  "explorations/`slug'/output"
capture mkdir "`out'"
capture mkdir "`out'/tables"
capture mkdir "`out'/objects"
capture mkdir "`out'/logs"
log using "`out'/logs/[NN]_[script_name].log", replace text

* --- Load ---------------------------------------------------------------------
use "data/cleaned/analysis_panel.dta", clear
* Compare row counts, key uniqueness, types, dates, labels, missing codes and
* numerical precision against the preparation record before estimating.

* --- Estimation ---------------------------------------------------------------
* eststo clear
* eststo m1: reghdfe y d x_controls, absorb(unit_id year) vce(cluster unit_id)

* --- Export (bare tabular, INV-13; no \begin{table}, no notes) ----------------
* esttab m1 using "`out'/tables/reg_main.tex", replace ///
*     booktabs nofloat nonotes nomtitles nonumbers se star(* 0.10 ** 0.05 *** 0.01) ///
*     b(%9.3f) se(%9.3f) label
* Inspect the generated file: it must contain a complete bare tabular environment.
* Choose significance formatting from the target journal profile.
* estimates save "`out'/objects/est_main.ster", replace

log close
