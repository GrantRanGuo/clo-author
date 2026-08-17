# Explorations

**Explorations are the record; the manuscript is the claim.**

Every analysis, robustness check, dead end, and prototype lives here and is kept. Nothing reaches
`manuscript/tables/` or `manuscript/figures/` except by the PI running `/promote` on a specific file
(copy + SHA-256 row in `manuscript/PROMOTIONS.md`). Full rule: `.claude/rules/explorations.md`.

## How It Works

1. **Create** — `explorations/<slug>/` (kebab-case) with `README.md` from `templates/exploration-readme.md`,
   `SESSION_LOG.md`, and `output/{tables,figures,objects}/`. Add a line to the index below.
2. **Work freely** — 60/100 quality threshold here (80 for `scripts/` and the manuscript). Code may live in
   `explorations/<slug>/R/` (or `python/`, `julia/`) or, for the orchestrated pipeline, in `scripts/<lang>/` —
   but **all outputs land in `output/`**.
3. **Request** — end with `results_summary.md` and a *Promotion Request* table (candidate → target → script → why).
4. **PI decides** — `/promote <path> --reason "..."` for what belongs in the paper; the rest stays here.
5. **Close** — move to `ARCHIVE/completed_<slug>/` or `ARCHIVE/abandoned_<slug>/` with a README saying why.

## Structure

```
explorations/
├── README.md                 # This index
├── <slug>/
│   ├── README.md             # Goal, hypotheses, status, findings, promotion candidates
│   ├── SESSION_LOG.md        # 2-3 lines per session
│   ├── R/ | python/ | julia/ # Exploration-only code
│   ├── output/
│   │   ├── tables/           # bare tabular .tex
│   │   ├── figures/          # .pdf (+ .png)
│   │   └── objects/          # .rds / .pkl intermediates
│   └── results_summary.md
└── ARCHIVE/
    ├── completed_<slug>/
    └── abandoned_<slug>/
```

## Index

| Slug | Started | Status | One-line goal | Promoted? |
|------|---------|--------|---------------|-----------|
| _(none yet)_ | | | | |
