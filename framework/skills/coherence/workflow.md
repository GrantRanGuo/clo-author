# Advisory manuscript checks

Use this workflow for LaTeX references, citations, file links, numerical consistency candidates, and measured prose patterns. It produces diagnostics and coverage information. It never edits the manuscript, certifies results, changes readiness gates, or authorizes promotion.

**Input:** `$ARGUMENTS` — optional manuscript directory or reachable source scope. Infer the existing target from the request and project files. Defaults are project root `.` and `manuscript/main.tex`. All relative paths resolve under `--root`.

## Run the requested checks

1. Inspect the target and the script's `--help`. Run from the project root using the active host's actual shell capability:

   ```sh
   python3 scripts/paper_coherence.py --json quality_reports/coherence.json --markdown quality_reports/coherence.md
   ```

   Choose a distinct name when retaining an existing report. Outputs must be `.json` or `.md` under `quality_reports/`; bare `--json` prints JSON to stdout. No automatic source fixes are supported.

2. For another layout, use `--paper paper --main draft.tex`. To narrow findings, repeat `--scope manuscript/sections/name.tex` as needed. Each scope must be reachable from the main file. Definitions and tables remain global; inspect global coverage gaps even for a scoped report.

3. When English style counts are requested or useful for the current review, run `python3 scripts/style_metrics.py manuscript/ --json`. Directory input uses `sections/` when present; otherwise it selects all `.tex` files below the target. Files are counted individually without expanding includes. The report lists exact coverage. Use `--language en` to declare English, or `--language other` to suppress unsupported metrics. Automatic language detection is limited; Chinese or mixed CJK prose receives no English metrics. Missing canonical lists mean “not checked,” not zero hits.

## Interpret the evidence

- Report broken links, duplicate labels, missing parsed citation keys, and unmatched numbers with file/line evidence. Inspect the actual source before recommending corrections.
- Numerical checks recognize limited literal prose numbers and plain numeric table cells, with an explicit table reference in the same paragraph. Unsupported tables, derived/approximate claims, and numbers without table references remain unverified. A matching cell is a candidate, not proof of the intended row, column, estimand, unit, or provenance.
- Signs are preserved; scaling is never automatic. Only when table units establish proportions, pass `--proportion-table LABEL` to compare its estimate cells with explicit percentages or percentage points. This declares every estimate cell in that table to be a proportion: do not use it for mixed-unit tables. A reviewer must still verify percentage-point versus relative-percent interpretation.
- `--abstract-limit 150` is the default advisory word limit; `0` disables it. `--floats-at-end` and `--table1-treated-control` enable optional house-style diagnostics only when requested or applicable. They do not redefine local INV-23/24 or replace journal/paper-type rules.
- Both tools return 0 for completed advisory scans, including findings or incomplete coverage; invalid input or I/O failure returns 2. There is no `--strict`, `--fix`, deep-reading runner, automatic score, or pipeline gate. A zero exit code does not establish correctness or readiness.

Finish with concrete findings and checked/partial/not-checked coverage. Keep compilation, literature verification, output traceability, promotion hashes, and substantive review explicit. Phrase hits require editorial context; retain meaningful uncertainty. If repairs were also authorized, follow the relevant writing/research workflow. These commands themselves never repair sources.
