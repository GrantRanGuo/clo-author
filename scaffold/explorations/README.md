# Explorations

Explorations record the work behind manuscript claims. Keep analysis, diagnostics, robustness checks and prototypes under `explorations/<slug>/`; place computed artifacts under that exploration's `output/` directory.

## Workflow

1. Create an exploration using `templates/exploration-readme.md`, with a `SESSION_LOG.md` and output folders appropriate to the task.
2. Record inputs and producing code, run applicable checks, and keep the exploration index current. Follow `PROJECT.md` for output organization and `framework/rules/quality.md` for review requirements.
3. For inspection or cleaning, record relevant diagnostics and reproducibility details. When analysis produces estimates, write `results_summary.md` with uncertainty, checks and open warnings. Include a Promotion Request table only for manuscript candidates, with the source, target, producing script and reason.
4. The PI explicitly authorizes each specific promotion. Execute that authorized operation through `scripts/promote.py`; never copy results directly into protected manuscript result folders or manually edit their ledger. Manuscript paths come from `project-layout.json`.
5. Record completion or abandonment in the README. Keep sources of active promotions in place. Other completed or abandoned explorations may move to `ARCHIVE/` with their history.

See `framework/rules/explorations.md` for ownership, provenance and promotion requirements. A passing review does not authorize promotion or an Overleaf push; every Overleaf push needs its own explicit PI approval for the exact prepared draft and destination.

## Index

| Slug | Started | Status | One-line goal | Promoted? |
|------|---------|--------|---------------|-----------|
| _(none yet)_ | | | | |
