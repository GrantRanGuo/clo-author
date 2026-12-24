# Advisory manuscript checks

Use this workflow for LaTeX references, citations, file links, numerical consistency candidates, and measured prose patterns. It produces diagnostics and coverage information. It never edits the manuscript, certifies results, changes readiness gates, or authorizes promotion.

**Input:** `$ARGUMENTS` — optional manuscript directory or reachable source scope. Infer the existing target from the request and project files. Defaults come from `project-layout.json`, or `manuscript/main.tex` when absent. All relative paths resolve under `--root`. Inspect the configured paths with `python3 scripts/project_layout.py show`; substitute those paths in the examples below.

## Run the requested checks

1. Inspect the target and run `python3 scripts/paper_coherence.py --help` from the project root. For chat-only diagnostics, run `python3 scripts/paper_coherence.py --json` to print JSON to stdout. To save requested reports, run the following command.

   ```sh
   python3 scripts/paper_coherence.py --json quality_reports/coherence.json --markdown quality_reports/coherence.md
   ```

   Choose distinct filenames when retaining existing reports. Save only `.json` or `.md` files under `quality_reports/`. The scanner never edits the source.

   If a saved report's summary omits requested details, use the host's native file reader (`Read` in Claude) to open the JSON produced by this scan. For numerical claims, check `raw`, `file`, `line` and `status` in `coverage.numerical.claims` before summarizing. If the scan or read is denied, report the blocked step as pending.

2. For another layout, use `--paper paper --main draft.tex`. To narrow findings, repeat `--scope manuscript/sections/name.tex` as needed. Each scope must be reachable from the main file. Definitions and tables remain global; inspect global coverage gaps even for a scoped report.

3. When English style counts are requested or useful for the current review, run `python3 scripts/style_metrics.py manuscript/ --json`. Directory input uses `sections/` when present and otherwise selects all `.tex` files below the target. Check the listed files. The tool scans them individually without expanding includes. Sentence and phrase matches stop at paragraph and file boundaries. Use `--language en` to declare English or `--language other` to suppress English metrics. Automatic language detection is limited. Detected CJK or mixed CJK prose suppresses English metrics even with `--language en`.

## Interpret the evidence

- Report broken links, duplicate labels, missing parsed citation keys, and unmatched numbers with file/line evidence. Inspect the actual source before recommending corrections.
- Numerical checks recognize limited literal prose numbers and plain numeric table cells, with an explicit table reference in the same paragraph. Unsupported tables, derived/approximate claims, and numbers without table references remain unverified. A matching cell is a candidate, not proof of the intended row, column, estimand, unit, or provenance.
- For a headline finding, interpret matches and misses using the original value and locations in the claim-source map. Two correctly rounded displays can differ. Follow `framework/skills/write/templates/claim-source-map.md` for manual checks within scope. This scan does not inspect slides or update the map.
- Both scanners exclude literal table environments from prose. Coherence recognizes `tblr`, `longtblr` and `talltblr` boundaries and simple `label = {tab:main}` keys. It leaves their cells unparsed. A float with a readable `tabular` panel alongside an unsupported panel counts as one partial table. Inspect the source locations under coverage gaps. A null `unsupported_numeric_cells` count means the scanner could not enumerate those cells.
- If a paragraph references any partial or unparsed table, check its numerical claims manually. The scanner marks these comparisons `not_checked`, even if a readable panel contains a possible match. Check `compared` and the individual claims because partial coverage can include zero comparisons. Separate paragraphs citing only fully parsed tables remain eligible.
- Signs are preserved; scaling is never automatic. Only when table units establish proportions, pass `--proportion-table LABEL` to compare its estimate cells with explicit percentages or percentage points. This declares every estimate cell in that table to be a proportion: do not use it for mixed-unit tables. A reviewer must still verify percentage-point versus relative-percent interpretation.
- `--abstract-limit 150` is the default advisory word limit; `0` disables it. `--floats-at-end` and `--table1-treated-control` enable optional house-style diagnostics only when requested or applicable. They do not redefine local INV-23/24 or replace journal/paper-type rules.
- A `null` value for `metrics` means English counts were withheld. Within `hits`, `null` means the list was unavailable and `{}` means the available list had no matches. Inspect `gaps` before interpreting coverage.
- `hits.ai_vocabulary` is a legacy name for vocabulary matches. `off_by` is the observed sentence length median minus the guide median in words, when both are available. Neither establishes authorship, poor writing or a score. Read each relevant passage against the argument and the author's preferences. Check a binding limit using the project's or venue's own counting convention.
- Both tools return 0 for completed advisory scans, including findings or incomplete coverage; invalid input or I/O failure returns 2. There is no `--strict`, `--fix`, deep-reading runner, automatic score, or pipeline gate. A zero exit code does not establish correctness or readiness.

Finish with concrete findings and checked/partial/not-checked coverage. Keep compilation, literature verification, output traceability, promotion hashes, and substantive review explicit. Phrase hits require editorial context; retain meaningful uncertainty. If repairs were also authorized, follow the relevant writing/research workflow. These commands themselves never repair sources.
