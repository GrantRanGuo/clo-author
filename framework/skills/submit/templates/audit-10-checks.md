# Verifier Submission-Mode Audit: 10 Checks

Use `framework/agents/verifier.md` for execution and `framework/rules/quality.md` for states and scoring. Standard mode selects affected checks 1–4; submission mode covers all applicable checks 1–10. Record pending required checks and substantively justified exclusions.

## Standard Checks (When Applicable)

### 1. LaTeX Compilation
- Paper compiles cleanly via `latexmk`
- No undefined citations
- Count overfull `\hbox` warnings
- PDF generated successfully

### 2. Script Execution
- All scripts run without errors
- Output files created
- File sizes > 0

### 3. File Integrity
- Every `\input{}` and `\include{}` resolves to an existing file
- Every referenced table in `manuscript/tables/` exists
- Every referenced figure in `manuscript/figures/` exists

### 3b. Promotion Ledger
- Standard: `python3 scripts/promote.py verify`; submission: add `--strict`; record exit status and findings (INV-23)
- Submission: every active promotion's `script` is under `scripts/` (replication-ready)

### 4. Output Freshness
- Output revisions/hashes and run evidence match the producing code/inputs; timestamps alone are insufficient
- No stale outputs (generated before latest code change); no `STALE` promotions left undecided

## Submission Checks (Additional)

### 5. Package Inventory
- All scripts present and numbered sequentially
- Master script exists (runs everything in order)
- No orphan scripts (scripts not called by master)

### 6. Dependency Verification
- Record environment versions for languages actually used: Python dependencies; Stata version/ado packages; R lock/session info; Julia project/manifest
- Non-standard packages documented with install instructions

### 7. Data Provenance
- Every dataset has a documented source
- Access instructions for restricted data
- No hardcoded paths
- Data availability statement present

### 8. Execution Verification
- Run master script end-to-end in an authorized isolated copy/output location; preserve production
- Capture all output and errors
- Report runtime

### 9. Output Cross-Reference
- Every table and figure in the paper traced to a specific script
- No orphan outputs (generated but not referenced)
- No missing outputs (referenced but not generated)

### 10. README Completeness (AEA Format)
- Data availability statement
- Computational requirements (software, packages, hardware, runtime)
- Description of programs (numbered, with inputs/outputs)
- Instructions for replication
- List of tables and figures with generating scripts

## Content Invariants Checked

The verifier also enforces these invariants (any violation is FAIL):
- INV-9: `biblatex` + `biber`, not `natbib` + `bibtex`
- INV-10: `hyperref` loaded second-to-last; `cleveref` after
- INV-14: recorded RNG initialization and deterministic parallel substreams in the language used
- INV-15: All packages loaded at top
- INV-16: No absolute paths
- INV-19: No prohibited functions (`setwd()`, `rm(list = ls())`, `install.packages()`, `attach()`)

## Scoring

Apply the verifier mapping and weights in `framework/rules/quality.md`. Required unavailable or incomplete checks block readiness as pending; a provisional score is not final PASS.
