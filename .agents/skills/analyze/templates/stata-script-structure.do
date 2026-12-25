* Loan spreads in basis points, with and without borrower leverage (Table 3)
* [NN]_[script_name].do  |  [Project Name]
* Input     data/cleaned/analysis_panel.dta, one row per loan_id
* Outputs   explorations/main-analysis/output/ under tables/, objects/ and logs/
* Every successful fit saves its .ster and actual loan IDs. The table has
* a companion CSV linking its columns to the run IDs used for these files.
* These are ordinary outputs. Run a paired B1 check only on explicit request.
* Setup     Create the exploration folder before running. Adapt the example below.
* Requires  reghdfe, ftools and estout, provisioned separately
* Run the complete do-file from the project root through the Stata MCP runner.

version 17
clear all
set more off
set varabbrev off
* set seed 12345   // set once if the analysis uses random draws

* --- Paths and attempt IDs ----------------------------------------------------
local slug "main-analysis"
local out  "explorations/`slug'/output"
local batch "R001"   // use a fresh suffix for every invocation, including retries
capture mkdir "`out'"
capture mkdir "`out'/tables"
capture mkdir "`out'/objects"
capture mkdir "`out'/logs"
log using "`out'/logs/loan_spreads-`batch'.log", text name(table_run)

* --- Python handoff -----------------------------------------------------------
use "data/cleaned/analysis_panel.dta", clear
* Check keys, counts, types, dates, labels, missing codes and precision against
* the preparation record. Replace the illustrative definitions with your own.

* --- Worked example. Adapt before removing the block comment. -----------------
* Follow framework/skills/analyze/references/specification-history.md.
* The driver must successfully register both attempts before invoking Stata.
* For batch R001 the spec IDs baseline and with_leverage give run IDs
* baseline-R001 and with_leverage-R001. Use logs/<run_id>.log for each start.
* After Stata exits, import each recorded logs/<run_id>.csv with finish --from-csv
* even on failure. Investigate missing rows and leave those attempts open.
* Record reporting decisions separately. Only one writer appends to attempts.csv.
/*
isid loan_id
assert inlist(eligible, 0, 1)
* Source: [Python preparation script and codebook section].
* Python marks loans with an issue date and a matched borrower as eligible.
* year is the calendar year the loan was issued.
* exposed = 1 if the policy applied to the borrower by the issue date.
* At the prior fiscal year-end, log_assets is the natural log of assets in
* USD millions and leverage is debt divided by assets, expressed as a ratio.
* Loans to the same borrower may share shocks. Cluster within borrower.
* Use the labels supplied with the data and verify them before export.

* One ordered list drives estimation, the table and its column map.
local columns "baseline with_leverage"
eststo clear
local first_rc 0
foreach spec_id of local columns {
    * Record the dispatch immediately before the fit.
    local run_id "`spec_id'-`batch'"
    local result "`out'/logs/`run_id'.csv"
    confirm new file "`result'"
    log using "`out'/logs/`run_id'.log", text name(fit)
    tempname trace beta stderr record
    local attempts "`out'/logs/attempts.csv"
    capture confirm file "`attempts'"
    local new_trace = (_rc == 601)
    file open `trace' using "`attempts'", write text append
    if `new_trace' file write `trace' "spec_id,run_id" _n
    file write `trace' "`spec_id',`run_id'" _n
    file close `trace'

    * --- Table 3. Unweighted loan spreads, in basis points ---------------------
    capture noisily {
        * Column 1. Compare exposure within borrowers, allowing for year effects.
        if "`spec_id'" == "baseline" {
            eststo baseline: reghdfe spread_bp exposed log_assets ///
                if eligible == 1, absorb(borrower_id year) vce(cluster borrower_id)
        }
        * Column 2. Adjust for prior indebtedness. Missing leverage can drop loans.
        else if "`spec_id'" == "with_leverage" {
            eststo with_leverage: reghdfe spread_bp exposed log_assets leverage ///
                if eligible == 1, absorb(borrower_id year) vce(cluster borrower_id)
        }
        else error 198
    }
    local estimator_rc = _rc
    local fit_rc = `estimator_rc'
    local evidence_rc 0
    if !`estimator_rc' {
        * An omitted coefficient can invalidate the result even if Stata
        * returned a model. Preserve the model and record the failed check.
        capture noisily {
            scalar `beta' = _b[exposed]
            scalar `stderr' = _se[exposed]
            if missing(`beta', `stderr', e(N)) | `stderr' <= 0 | e(N) <= 0 error 498
        }
        local fit_rc = _rc
        if `fit_rc' display as error "Fit returned but validation failed for `run_id' (rc `fit_rc')"

        * Save the actual sample before another fit or estimates use.
        * An evidence error must not change the recorded fit outcome.
        tempname used_loans
        capture noisily {
            local n_fit = e(N)
            estimates save "`out'/objects/`run_id'.ster"
            frame put loan_id if e(sample), into(`used_loans')
            frame `used_loans': isid loan_id
            frame `used_loans': quietly count
            if r(N) != `n_fit' error 459
            frame `used_loans': save "`out'/objects/`run_id'-loans.dta"
        }
        local evidence_rc = _rc
        capture frame drop `used_loans'
        if `evidence_rc' display as error "Incomplete evidence for `run_id' (rc `evidence_rc')"
    }

    * --- History. Keep failed attempts and propagate either error. -------------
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
    if `history_rc' {
        capture log close fit
        capture log close table_run
        if `fit_rc' exit `fit_rc'
        exit `history_rc'
    }
    * Try both registered models. Return the first failure before exporting.
    if !`first_rc' local first_rc = cond(`fit_rc', `fit_rc', `evidence_rc')
    log close fit
}

* --- Export only when both fits and their evidence are complete ---------------
if `first_rc' {
    log close table_run
    exit `first_rc'
}
local table "loan_spreads-`batch'.tex"
local mapping "`out'/tables/loan_spreads-`batch'-models.csv"
confirm new file "`mapping'"
esttab `columns' using "`out'/tables/`table'", ///
    booktabs nofloat nonotes nomtitles nonumbers se label ///
    b(%9.3f) se(%9.3f) star(* 0.10 ** 0.05 *** 0.01)

* The table omits headings. Record the actual order alongside it.
tempname map
file open `map' using "`mapping'", write text
file write `map' "table,column,spec_id,run_id,outcome,label,units" _n
local column 0
foreach spec_id of local columns {
    local ++column
    file write `map' "`table',`column',`spec_id',`spec_id'-`batch',spread_bp,Loan spread,basis points" _n
}
file close `map'
* Match stars to the journal. Check row labels in the bare tabular and check
* the manuscript headings and units against the named fits in export order.
* Compare loan IDs across the two saved samples.
*/

log close table_run
