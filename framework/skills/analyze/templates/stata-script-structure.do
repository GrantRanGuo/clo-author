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
local run_id "S1-R001"  // assign a fresh ID for each attempt, including retries
local fit_log "`out'/logs/`run_id'.log"
log using "`fit_log'", text  // refuse to replace a previous run

* --- Load ---------------------------------------------------------------------
use "data/cleaned/analysis_panel.dta", clear
* Compare row counts, key uniqueness, types, dates, labels, missing codes and
* numerical precision against the preparation record before estimating.

* --- Estimation ---------------------------------------------------------------
* eststo clear
* eststo m1: reghdfe y d x_controls, absorb(unit_id year) vce(cluster unit_id)

* Optional single-fit example. Adapt the design before enabling this block.
* The driver calls scripts/spec_history.py start before this do-file with the
* same IDs and log path. On success or failure, import the saved row via
* scripts/spec_history.py finish main-analysis --run S1-R001 --from-csv
* explorations/main-analysis/output/logs/S1-R001.csv (one command).
* Keep one writer for attempts.csv. A dispatch can fail before a result exists.
* Missing CSV leaves the run open. Record inclusion separately after review.
/*
local spec_id "S1"
local result "`out'/logs/`run_id'.csv"
confirm new file "`result'"
tempname trace beta stderr record
local attempts "`out'/logs/attempts.csv"
capture confirm file "`attempts'"
local new_trace = (_rc == 601)
file open `trace' using "`attempts'", write text append
if `new_trace' file write `trace' "spec_id,run_id" _n
file write `trace' "`spec_id',`run_id'" _n
file close `trace'

capture noisily {
    eststo m1: reghdfe y d x_controls, absorb(unit_id year) vce(cluster unit_id)
    scalar `beta' = _b[d]
    scalar `stderr' = _se[d]
    if missing(`beta', `stderr', e(N)) | `stderr' <= 0 | e(N) <= 0 error 498
}
local fit_rc = _rc
capture noisily {
    file open `record' using "`result'", write text
    file write `record' "run_id,spec_id,estimate,se,n,rc" _n
    file write `record' "`run_id',`spec_id',"
    if `fit_rc' {
        file write `record' ",,,`fit_rc'" _n
    }
    else {
        file write `record' %25.17e (`beta') "," %25.17e (`stderr') "," %21.0f (e(N)) ",0" _n
    }
    file close `record'
}
local history_rc = _rc
if `fit_rc' | `history_rc' {
    capture log close
    if `fit_rc' exit `fit_rc'
    exit `history_rc'
}
*/

* --- Export (bare tabular, INV-13; no \begin{table}, no notes) ----------------
* esttab m1 using "`out'/tables/reg_main.tex", replace ///
*     booktabs nofloat nonotes nomtitles nonumbers se star(* 0.10 ** 0.05 *** 0.01) ///
*     b(%9.3f) se(%9.3f) label
* Inspect the generated file: it must contain a complete bare tabular environment.
* Choose significance formatting from the target journal profile.
* estimates save "`out'/objects/est_main.ster", replace

log close
