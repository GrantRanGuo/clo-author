# Coding Standards: Stata

These standards apply to Stata code written in clo-author, including standalone requests. Follow `framework/rules/language-policy.md`. Discover the host's Stata MCP runner and log reader. If execution is unavailable, identify the pending step and continue applicable static checks.

---

## 1. Runtime and Execution

- **Stata 17+**; state `version 17` at the top of every do-file
- The **do-file is the minimum unit**. Write the complete `.do`, run it through the available authorized runner and read the log. No interactive command sequences.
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

### Write for the coauthor reading the next column

Start each analysis block with the question or table it addresses. A reader should be able to point to the fit behind a column, explain what changed from its neighbor and locate the evidence for the sample used.

- Name the observation unit and key. State the outcome's units, the exposure coding and what makes a row eligible. For prepared variables, point to the defining step or codebook. Explain consequential exclusions, timing and inference choices where they enter.
- Give variables and stored models descriptive names. Keep the outcome, regressors, sample restriction, weights, fixed effects and standard-error options visible together. A shared control list can be a nearby, plainly named local. Show additions and exceptions at the fit.
- Loop over outcomes that share a specification. Write distinct models side by side when the comparison matters. Avoid switches, nested macros and generated commands that make readers reconstruct the design. Keep logging and export mechanics separate from the model definitions.
- Carry labels and units with the outcome or model they describe. Export named fits in the intended order. Check the rendered headings, rows and column order against those fits after adding or reordering results.

For example, the [two-column loan analysis](../skills/analyze/templates/stata-script-structure.do) adds leverage in the second column. Both fits use the same eligibility flag. Missing leverage and estimator exclusions can still change the loans used. Equal counts alone cannot establish a match. Preserve the specified sample rule unless the researcher authorizes a change.

### B1 readiness for every new estimation do-file

Build evidence capture into the first run and every retry, including exploratory, diagnostic, robustness and unreported models. A shared driver can supply the same evidence. Setup and preparation alone have no fits to record. Preserve existing analyses unless the task calls for changes.

1. Give each specification a stable ID and each attempt a fresh run ID. Preserve a separate log and the actual return code for each attempt. Follow the [specification history](../skills/analyze/references/specification-history.md) for substantive estimates. Keep failed attempts visible and never reuse another fit's evidence.
2. On every successful fit, save the full native estimates with `estimates save` to a unique `.ster` file. Before another fit or reload, save the actual observation keys from live `e(sample)` to a matching `.dta`, CSV or TSV. Include all key dimensions, preserve precision and protect sensitive IDs. Save only retained keys or use an explicit 0/1 membership flag. Check complete, unique keys and reconcile the retained count with `e(N)`. An eligibility flag cannot substitute for actual membership. `estimates use` resets `e(sample)`.
3. Export the results and record the ordered mapping from table columns or result rows to specification and run IDs, labels and units. Reuse an existing ledger when it supplies that mapping. Keep a machine-readable result for successful fits without a table. Make the input files, root convention, model IDs, key fields, evidence paths and exports recoverable from the script and summary.
4. Use project-relative paths and predictable filenames with one model ID per estimate and sample file. For B1, use a file ID of at most 120 letters, digits, underscores or hyphens, starting with a letter or digit. Map other history IDs to safe aliases. Follow the [supported path and file conventions](../skills/tools/references/stata-reproduce.md). A candidate file and comparison configuration are unnecessary at creation.

If evidence capture fails, retain the true fit outcome, surface the error and mark readiness incomplete. If the estimator lacks usable membership, the reported count differs by design (for example, expanded frequency weights), or data restrictions prevent retaining keys, preserve the design and record the limitation. Never invent keys or change the estimator to pass a check.

Check these artifacts on the ordinary run. **Run the paired B1 comparison only on explicit request.** A single run cannot establish equivalence.

### Editing an existing analysis

For readability edits, preserve the caller, inputs, macro scope, research choices and output interfaces. Flag suspected substantive errors separately. For a refactor, compare the original and revised runs from the same entry point and inputs, keeping their evidence separate. Check sample keys, estimates and uncertainty at full precision with documented tolerances, then verify labels, units, order and exported files. Report any checks that remain pending. A successful rerun alone cannot establish equivalence.

## 3. Estimation Discipline

- Check extended missing values with `missing()` before comparisons. For an observed-case share, report eligible, missing and nonmissing counts. Condition the numerator and denominator on the same valid observations. Leave the share undefined for an empty denominator.
- Check CDF values in [0, 1] on a sorted grid and require interior probabilities before computing finite normal quantiles. Prespecify absolute and relative tolerances for numerical comparisons. Reject material errors and document any justified roundoff corrections.
- Justify the covariance model from assignment, sampling and dependence. For IV report first stages, rank and design-appropriate weak-identification diagnostics.
- For staggered DiD match cohort, controls and aggregation to the estimand. For RDD inspect distinct support on both sides before choosing a bandwidth or density test. Repeated scores alone cannot justify clustering.
- Store results with `eststo`; never retype numbers

## 4. Output (INV-13 / INV-18)

- Tables: `esttab` with `booktabs nofloat nonotes nomtitles nonumbers` → complete bare `tabular` only, no `\begin{table}`, no notes — to `explorations/<slug>/output/tables/*.tex`
- Keep native estimates and sample files under the exploration output directory, for example `output/objects/`. Use `putexcel` or `export delimited` for additional portable outputs.
- Preserve a distinct log for each attempt, including retries. Use `log using "explorations/<slug>/output/logs/<run_id>.log", text` and the same ID in the [specification history](../skills/analyze/references/specification-history.md).
- Use Python or supplemental R for figures under the language policy. For an applicable Stata graph, export the PDF to `explorations/<slug>/output/figures/` without an in-graph title (INV-12).

## 5. Prohibited

| Pattern | Use instead |
|---|---|
| `cd` anywhere | paths relative to project root |
| `ssc install` in pipeline scripts | header dependency list + `setup_ado.do` |
| absolute paths (`C:\`, `/Users/…`) | `local`s from project root |
| retyping coefficients into text/tables | `eststo`/`esttab`, `estimates save` |
| `preserve`/`restore` spanning half the script | build separate frames or temp files |
| unlogged runs of estimation scripts | `log using … , text` with a fresh run ID |

## 6. Cross-Language Handoff

- Python → Stata: `df.to_stata("data/cleaned/x.dta", write_index=False)`; value labels documented in `data/docs/`
- Stata → R/Python: `save` `.dta` (read with `haven`/`pandas.read_stata`) or `export delimited`
- Variable names: lower_snake_case everywhere; the paper-to-code naming map covers all three languages

For a complete `tabular`, omit `fragment`: esttab uses that option to suppress opening/closing specifications. `nofloat nonotes` removes the float and automatically generated notes. Confirm the actual exported file. See the [esttab help](https://raw.githubusercontent.com/benjann/estout/master/esttab.hlp).
