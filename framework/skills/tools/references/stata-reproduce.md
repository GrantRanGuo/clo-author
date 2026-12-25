# Compare two Stata do-files on demand

Use this only when asked to check reproducibility. Given an original and a candidate, prepare two fresh copies, run both through the host's Stata MCP and check their results. No hook invokes this workflow. It never authorizes changes to a live script, a registered result or a manuscript.

## Establish the comparison

Read the two programs, their existing driver, input register and output contract. Resolve paths from the active project root. Look up the approved original, candidate and prepared inputs before asking for missing choices. If the user provides files but no configuration, build a local JSON file from that evidence. Preserve the original output names and source bytes. Set the expected model IDs and exports from the original design or its checked archive, independently of what the candidate happens to emit.

Each script must already save one `.ster` and one sample file per fit. Capture unique observation keys **while `e(sample)` is live**, before another fit or reload. Save only retained rows or provide an indicator column. Verify this in the actual scripts. A reloaded estimate cannot establish membership. For example, a disposable firm-year script can record the keys immediately after estimation.

~~~stata
estimates save "`out'/objects/`id'.ster"
frame put firm year if e(sample), into(used)
frame used: isid firm year
frame used: export delimited using "`out'/samples/`id'.csv"
frame drop used
~~~

If evidence is missing, report the gap. Within an authorized replay, equivalent evidence capture may be added to both disposable copies and disclosed. Keep any required driver, attempt registration, dependency checks and logs intact. If the workflow cannot reproduce them, report an incomplete check. No invented inputs, selections, registrations or estimates.

## Example configuration

The following paths match the adapted loan example in `framework/skills/analyze/templates/stata-script-structure.do` with batch `R001`. Use the project's actual IDs, files and keys. For this example, store the JSON in the project root.

~~~json
{
  "project": ".",
  "before": "scripts/stata/02_loans.do",
  "after": "quality_reports/candidates/02_loans.do",
  "root": {"prefixes": ["data/", "explorations/"]},
  "inputs": ["data/cleaned/analysis_panel.dta"],
  "models": ["baseline-R001", "with_leverage-R001"],
  "objects": "explorations/main-analysis/output/objects/{model}.ster",
  "samples": "explorations/main-analysis/output/objects/{model}-loans.dta",
  "keys": ["loan_id"],
  "exports": [
    "explorations/main-analysis/output/tables/loan_spreads-R001.tex",
    "explorations/main-analysis/output/tables/loan_spreads-R001-models.csv"
  ]
}
~~~

- `project` defaults to the JSON file's parent. Paths are relative to that project. The candidate may be an external file. Both programs run with the original relative filename. Use explicit files, no globs, raw inputs, mirrors or links. Include all project-local dependencies, such as frozen ado files. The optional `sha256` object maps registered input paths to expected lowercase SHA-256 digests. Check all available registered hashes. Both sides get separate copies. Reserve enough space and use a location permitted for these data.
- Use one root mapping. `{"local":"root"}` redirects a single `local root "."` declaration. `{"global":"PROJ_ROOT"}` sets the root consumed by `local root "$PROJ_ROOT"`. `{"prefixes":["data/","explorations/"]}` redirects literal paths starting just after a double quote. Specify the actual initial directory names. The program does not change the working directory.
- For new models use distinct IDs of at most 120 letters, digits, underscores or hyphens, starting with a letter or digit. Link other history IDs to compatible file IDs. Use `{model}` exactly once in each filename. All matching files must belong to those models. Use CSV, TSV or Stata datasets for samples. For a full panel add `"indicator": "in_sample"` with 0 or 1 in every row. For native samples use a numeric indicator. Keys must be unique and complete, including on excluded rows. Preserve string IDs and enough precision to distinguish numeric keys. The retained count must equal `e(N)`. This contract does not support frequency weights that make those counts differ.
- Declare every table, model ledger and test export that matters, including the file establishing column order. Model IDs pair the files. The extraction follows the configured order, so it cannot independently establish execution or presentation order. Check the logs and rendered labels when relevant.

## Prepare, inspect, execute and compare

1. From the active runner project, use `python3 scripts/stata_reproduce.py prepare CONFIG --run DIR` with a new directory in an existing approved private parent. Keep sensitive files outside version control. The command creates a manifest, two project trees, source snapshots, and two complete runner files under a new `.statamcp/reproduce-…/` directory. It does not execute Stata.
2. Inspect the two printed runners before dispatch. Check all reads, writes, macros, path fallbacks, inputs, side effects and destinations against the request. **Path redirection is not a sandbox.** Only use trusted, self-contained do-files whose writes stay inside their own staged tree. Stop before execution on unresolved writes, hard-coded live destinations, external commands or missing dependencies. Do not run the project originals. Preserve the named `b1trace` log and allow the script to reach the extraction at the end. Early exit, closing all logs or bypassing the epilogue leaves incomplete evidence.
3. Discover the host's Stata do-file and log tools. Submit the printed `before.do` and `after.do` separately through Stata MCP from that same project root and environment. Read both logs. A missing tool, error or interrupted run is incomplete. Preserve failed evidence. For retries prepare a fresh directory. Do not replace the logs or manually supply a success marker.
4. After both calls finish, run `python3 scripts/stata_reproduce.py compare DIR` from the same root. This finalizes once. Review `result/report.md` and `result/report.json`. Successful comparisons also record the file hashes in `result/evidence.json`. Preserve the manifest, private runner copies and evidence together. Report the exact scope, status, any differences by model, missing checks and paths to the reports. No automatic promotion or edits follow a match.

| Exit | Interpretation |
|---|---|
| 0 | Prepare succeeded, or compare found an exact match on the declared evidence. |
| 1 | Complete comparison with a difference. Inspect the reported models or exports before accepting a refactor. |
| 2 | Incomplete or invalid. Inspect the diagnostic and logs. A setup error may occur before a report can be written. |

The comparison uses key sets independent of row order, coefficient names and order, full-precision `e(b)` and `e(V)`, standard errors from the diagonal, stored scalars, estimator, outcome, absorbed effects, clustering and variance method. Missing ancillary Stata scalars retain their missing codes. Missing coefficients and covariance entries cannot pass. Non-native exports compare byte for byte, including whitespace, labels and row order. Native `.dta` exports compare Stata's full-precision delimited data, schema and displayed values, excluding container timestamps. Unused value-label definitions, dataset notes and undeclared files are outside the comparison. A match covers the specified runs and inputs. Assess design validity, upstream preparation and manuscript claims separately.
