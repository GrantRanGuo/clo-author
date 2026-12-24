# Explorations

Keep the record of each analysis, robustness check and prototype here, including work that stops early.
Follow the [shared exploration and promotion rule](../framework/rules/explorations.md).

## How It Works

1. **Create** `explorations/<slug>/` with the [README template](../templates/exploration-readme.md),
   `SESSION_LOG.md` and the output folders needed for the task. Add a line to the index below.
2. **Check the work.** Record the inputs, scripts, checks and unresolved issues. A short session log can
   cover a quick check. Follow the [quality rule](../framework/rules/quality.md) for independent review
   of substantive work and graduation of code into `scripts/`. There is no separate exploration score.
3. **Report what the task produced.** Save computed artifacts under `explorations/<slug>/output/`.
   - For inspection or cleaning, record diagnostics and enough detail to reproduce the work.
   - When analysis produces estimates, write [`results_summary.md`](../framework/skills/analyze/templates/results-summary.md)
     with sample sizes, uncertainty, diagnostics, robustness and sanity checks. Carry open warnings alongside the findings.
   - Include a Promotion Request table only for manuscript candidates. Record the source, proposed target,
     producing script and reason once, in the README or results summary. A descriptive figure can qualify without estimation.
4. **Promote only with explicit PI authorization** for the specific result and operation. The coordinating
   assistant may execute that request through `/promote`, which records the copy and SHA-256 in the
   configured manuscript's `PROMOTIONS.md`. A passing review or code graduation grants no promotion authority.
5. **Close** by recording the outcome in the README. Keep sources of active promotions in place.
   Other completed or abandoned explorations may move to `ARCHIVE/` with their history.

## Structure

```
explorations/
├── README.md                 # This index
├── <slug>/
│   ├── README.md             # Goal, status, findings and any manuscript candidates
│   ├── SESSION_LOG.md        # 2-3 lines per session
│   ├── python/ | stata/      # Preparation and estimation
│   ├── R/ | julia/           # R supplements, Julia only on request
│   ├── output/
│   │   ├── tables/           # bare tabular .tex
│   │   ├── figures/          # .pdf (+ .png)
│   │   ├── objects/          # Saved estimates and intermediate data
│   │   └── logs/             # Execution logs
│   └── results_summary.md    # When analysis produces estimates
└── ARCHIVE/
    ├── completed_<slug>/
    └── abandoned_<slug>/
```

## Index

| Slug | Started | Status | One-line goal | Promoted? |
|------|---------|--------|---------------|-----------|
| _(none yet)_ | | | | |
