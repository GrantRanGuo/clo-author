# Record every substantive estimation attempt

The estimating driver records what ran, including null estimates, sensitivity analyses, unsuccessful fits and retries. Connect the driver once per exploration. Reuse equivalent structured results and logs where available. Keep inspection, cleaning and individual simulation draws out of this register. For simulations record the design cells and link to their replication logs.

## Identify the run

- Use a stable `spec_id` for a given estimand, outcome, model, sample rule, weights and inference. A changed design needs a new ID. Give each attempt a unique `run_id`, including retries. Use letters, digits, dots, hyphens and underscores, starting with a letter or digit.
- Record when the specification was chosen relative to seeing outcomes as `before`, `after` or `unknown`. Preserve dates and plan references. Never infer prospective status from a file date. An exploratory addition can be useful even when absent from the original plan.
- Keep the plan's required IDs in a CSV with a `spec_id` header. A header-only plan means there were explicitly no prespecified requirements. An unavailable plan stays unavailable. Record actual dispatches independently in a CSV with `spec_id,run_id`, including unsuccessful dispatches. Both indexes may carry extra columns. Reuse a suitable existing index. Never derive the dispatch list from the history it tests.

## Capture in the driver

The following commands illustrate the sequence for one run. Substitute actual design fields and file paths from the project root. Preserve stable logs per attempt. In a script, pass argument lists directly and check every exit code. Use a single writer for each dispatch CSV.

```sh
python3 scripts/spec_history.py start main-analysis --spec S1 --run S1-R001 --timing before \
  --estimand 'Loan-level yield difference in percentage points' \
  --model 'Yield on treatment and controls with firm and year effects' \
  --sample 'Eligible issued loans' --weights equal --inference 'Firm clusters' \
  --log explorations/main-analysis/output/logs/S1-R001.log
```

Call `start` before the fit. Stop if registration fails. Choose one writer for the independent dispatch row. In the [Stata example](../templates/stata-script-structure.do), Stata writes the row just before estimation. An interruption before that point leaves an open, unlogged registration. If a master script already writes the dispatch list, omit those lines in Stata. Use the actual Stata runner. After it returns, even on a failed fit, import its CSV with header `run_id,spec_id,estimate,se,n,rc` if present.

```sh
python3 scripts/spec_history.py finish main-analysis --run S1-R001 \
  --from-csv explorations/main-analysis/output/logs/S1-R001.csv
```

A nonzero Stata return code records failure with empty numeric fields. Preserve that failure even if the import succeeded. On interruption keep the open attempt and investigate its log. If failure is documented and no row exists, use `finish ... --failure 'observed failure and reference'`. For other estimators the driver can pass the actual result via `finish ... --estimate=VALUE --uncertainty TEXT --n N` instead. Populate from the saved result or fit object, never by retyping. Use one focal coefficient per specification record and link the full results for all other quantities. Group comparisons by estimand.

Record the reporting decision separately for each successful attempt. Use `include`, `exclude` or `supersede` with a reason. A changed decision appends a new event. Retain all committed checks in the results summary even when excluded from the paper. No decision here authorizes promotion.

```sh
python3 scripts/spec_history.py decide main-analysis --run S1-R001 \
  --decision include --reason 'Planned main specification'
python3 scripts/spec_history.py check main-analysis \
  --plan explorations/main-analysis/required.csv \
  --attempts explorations/main-analysis/output/logs/attempts.csv
```

## Reconcile before handoff

Link `output/spec_history.jsonl` from the results summary. Keep original events intact. The helper appends locally on POSIX systems with file locking. Coordinate writers across machines. For a pipeline with an existing equivalent history, reconcile the same fields directly and document coverage instead of copying results manually.

Exit 0 with `RECONCILED` checks the declared IDs, decisions and presence of nonempty log files. A failed attempt stays visible after a successful retry. Inspect failed runs, additions outside the plan and unknown timing even on success. Exit 1 means incomplete coverage, such as an omitted attempt, a required specification without a current result, or missing input. Exit 2 means invalid input or an I/O error. Preserve partial work and report the gap. The checker cannot see attempts absent from both sources, establish execution or verify numerical accuracy. The critic compares actual logs and outputs against the history and summary.
