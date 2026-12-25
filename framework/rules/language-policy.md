---
paths:
  - "scripts/**"
  - "explorations/**"
---

# Language Policy

Assign languages by task. Preserve explicit project customizations and user instructions; a package example does not change the active host's tool availability or model settings.

| Task | Default | Execution and output |
|---|---|---|
| Cleaning, merging, variable construction | **Python** | pandas/polars or the project's established libraries; documented data handoff |
| Regression and estimation | **Stata** | Complete `.do` files through the available Stata MCP runner; inspect execution logs and saved estimates |
| Fetching with better source-specific tooling | **R**, when warranted | Use only the relevant source client and retain provenance |
| Figures | Python or supplemental **R** | Use the established plotting stack; choose ggplot2 when its capabilities serve the figure |
| Simulation, scraping, and pipeline glue | **Python** | Julia only on user request |

Document a justified deviation in the script header and in the results summary for estimates or the task record for other work. Do not silently switch an established estimation specification or source of truth merely because another language or tool is available. If the request leaves a consequential analytical choice unresolved, follow the shared authorization and dependency policy.

## Pipeline and Stata handoff

Number scripts globally by run order across `scripts/python/`, `scripts/stata/`, and, when used, `scripts/R/`. A master script or documented run order states the required runner and inputs for each stage. Reuse existing project structure where it is already clear.

Write a complete `.do` file before estimation. Discover the actual tools through the host adapter: names such as `stata_do` and `read_log` describe the intended capabilities, not guaranteed APIs. If the MCP runner is unavailable, report the blocked execution step. Use another installed Stata runner only when the host and task authorize it; do not claim execution from a do-file alone or replace Stata estimates with another language without the applicable authorization.

Use a reproducible `.dta` handoff from Python, for example `DataFrame.to_stata()`, and verify types, missing-value codes, labels, dates, and precision after loading in Stata. A CSV handoff needs explicit import and schema checks. Do not describe parquet as directly readable by `import delimited`. Never retype data or estimates manually.

For every new Stata estimation do-file, including a standalone request, follow **B1 readiness** in `framework/references/coding-standards-stata.md`. The first run must save a log per attempt and the native estimates and actual sample keys for each successful fit. Map model IDs to the exported results. Run the paired B1 comparison only on explicit request.

Adapt `framework/skills/analyze/templates/stata-script-structure.do` to the study. Load Python, R or Julia standards only for languages used.

## Reproducibility across languages

- Record dependencies and versions needed to reproduce the work. Install dependencies separately from analytical scripts under the applicable authorization.
- Use paths resolved from the project root; avoid machine-specific paths and changing the process working directory inside scripts.
- Set the random seed once when stochastic operations require it. Save the seed and relevant algorithm settings; an equal seed does not imply identical draws across languages.
- Preserve reusable cleaned data in `data/cleaned/`, documentation in `data/docs/`, and computed results and logs in `explorations/<slug>/output/`. Existing raw inputs and data mirrors remain immutable.
- Save the inputs, fitted estimates, and intermediate artifacts needed for reproduction and downstream work in suitable formats. R-specific `saveRDS()` guidance applies to R objects; Python/Stata do not require R serialization. Table and figure exports follow `content-standards.md`; result promotion follows `explorations.md`.
