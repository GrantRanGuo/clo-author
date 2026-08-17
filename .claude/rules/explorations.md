---
paths:
  - "explorations/**"
  - "manuscript/tables/**"
  - "manuscript/figures/**"
  - "manuscript/PROMOTIONS.md"
---

# Explorations and Promotion: The Record vs. The Claim

**Explorations are the record; the manuscript is the claim.**

Everything computed during the research process lives in `explorations/` and is kept (archived, never deleted). Nothing enters `manuscript/tables/` or `manuscript/figures/` except by explicit **promotion by the PI** of a specific artifact. Agents produce and *request*; the PI *promotes*. This keeps the manuscript free of orphans, makes provenance mechanical, and lets analysis churn without destabilising the paper.

---

## 1. Layout

```
explorations/
├── README.md                     # Index: one line per exploration + status
├── <slug>/                       # One folder per line of inquiry (kebab-case; the /analyze
│   │                             #   pipeline uses e.g. main-analysis, robustness-clustering)
│   ├── README.md                 # Goal, hypotheses, status, findings, promotion candidates
│   ├── SESSION_LOG.md            # 2-3 lines per working session
│   ├── R/ | python/ | julia/     # Exploration-only code (see §4 for where pipeline code lives)
│   ├── output/
│   │   ├── tables/               # bare tabular .tex (INV-13)
│   │   ├── figures/              # .pdf (+ .png for slides)
│   │   └── objects/              # .rds / .pkl / .jld2 intermediates
│   └── results_summary.md        # From analyze/templates/results-summary.md
└── ARCHIVE/
    ├── completed_<slug>/         # Results promoted or question answered
    └── abandoned_<slug>/         # Stopped; README says why (templates/archive-readme.md)

manuscript/
├── PROMOTIONS.md                 # The ledger — one row per promotion/revocation (§3)
├── tables/                       # ONLY promoted files
└── figures/                      # ONLY promoted files
```

**Output Organization** (`CLAUDE.md`: by-script / by-purpose) applies *inside* `output/tables|figures/` and to the promoted target path — e.g. `output/figures/estimation/coefplot_main.pdf` → `manuscript/figures/estimation/coefplot_main.pdf`.

---

## 2. Ownership Matrix

| Path | Coder / Data-engineer | Writer / Storyteller | Critics / Referees / Verifier | PI |
|---|---|---|---|---|
| `explorations/<slug>/**` | create, edit, run | read | read | anything |
| `explorations/ARCHIVE/**` | move into (with README) | read | read | anything |
| `manuscript/tables/**`, `manuscript/figures/**` | **never write** | **never write**; read promoted files | read; verifier runs `promote.py verify` | via `/promote` only |
| `manuscript/PROMOTIONS.md` | never | never | read | via `/promote` (may annotate by hand) |

Enforcement is layered: (a) this rule, (b) `protect-files.sh` blocks Edit/Write into `manuscript/tables|figures/` and `PROMOTIONS.md`, (c) `session-guard.py` blocks Bash commands that copy/redirect into those folders unless the command is `scripts/promote.py`, (d) the verifier fails submission if the ledger and the folders disagree.

Scripts that write directly to `manuscript/tables|figures/` are a **coder-critic Critical** finding (INV-18).

---

## 3. Promotion Protocol (copy + hash)

Promotion is a **copy**, not a link: the manuscript holds its own frozen file so the paper cannot change under the writer's feet. The ledger records the file's SHA-256 so drift is detected, not silent.

```
/promote <source> --reason "..." [--as tables/...|figures/...] [--script <path>]
/promote revoke <target> [--reason "..."]
/promote verify            # ledger <-> files <-> sources
/promote list
```
(`/promote` wraps `python3 scripts/promote.py`; the skill is user-invocable only.)

**What `add` does**
1. Refuses unless `<source>` is under `explorations/`
2. Copies to `manuscript/<target>` (default `tables/<basename>` for `.tex`, `figures/<basename>` for images)
3. Refuses to overwrite a *different* existing file unless `--force`; identical file = no-op
4. Appends a row to `manuscript/PROMOTIONS.md`: date · status · target · source · script · commit (`+dirty` if uncommitted) · sha256 · reason

**What `revoke` does** — deletes the manuscript file, appends a `revoked` row (history is never erased).

**What `verify` does** — for each active row: file exists (else FAIL `MISSING`), hash matches (else FAIL `MODIFIED`); source still exists and unchanged (else WARN `NO-SOURCE` / `STALE`); script recorded (else WARN `NO-SCRIPT`). Any file in `tables|figures/` without an active row → FAIL `UNLEDGERED`. Exit 1 on any FAIL (`--strict`: warnings fail too).

**Who promotes.** The PI. Agents end their reports with a *Promotion Request* list (see §5) — they never run `/promote`. A stale-source warning is a prompt for the PI to re-promote deliberately; it is not fixed automatically.

---

## 4. Code: Graduation Is Separate from Promotion

Two different events, deliberately decoupled:

| | Result promotion | Code graduation |
|---|---|---|
| What moves | a table/figure → `manuscript/` | a script → `scripts/<lang>/` (numbered pipeline) |
| Trigger | PI decision (`/promote`) | code quality ≥ 80, tests pass, replicates within tolerance |
| Recorded in | `PROMOTIONS.md` | exploration README ("graduated to `scripts/R/05_robustness.R`") |

- The orchestrated pipeline (`/analyze`) may write its scripts straight into `scripts/<lang>/` (numbered, master-runner layout) **but their outputs still go to `explorations/<slug>/output/`**.
- Ad-hoc explorations keep code in `explorations/<slug>/<lang>/` until it graduates.
- **At submission** the verifier requires that the `script` recorded for every active promotion lives under `scripts/` — a promoted result whose only producer is still inside an exploration is not replication-ready.

---

## 5. Lifecycle and Agent Duties

1. **Create** — `mkdir -p explorations/<slug>/{output/tables,output/figures,output/objects}`; README from `templates/exploration-readme.md`; add a line to `explorations/README.md`.
2. **Develop** — quality threshold 60/100 inside an exploration (vs 80 for `scripts/` and the manuscript). No plan required for small explorations (see §6). Log to `SESSION_LOG.md`.
3. **Report** — Coder / Data-engineer end with `results_summary.md` **and a Promotion Request table**:

   | Candidate (path under output/) | Proposed target | Producing script | Why it belongs in the paper |
   |---|---|---|---|

   Candidates should already satisfy manuscript standards (INV-1..13) — promotion does not reformat.
4. **Decide (PI)** — `/promote` each accepted candidate; ignore or reject the rest (they stay in the exploration).
5. **Write** — the Writer drafts only from promoted artifacts (`/promote list`) plus the exploration's `results_summary.md`; every number in the text traces to a promoted file (INV-11, INV-22).
6. **Close** — move the folder to `ARCHIVE/completed_<slug>/` or `ARCHIVE/abandoned_<slug>/` with a README explaining the outcome. Archived promotions stay valid; the ledger's `source` path is updated by hand if the PI wants `verify` to keep tracking the source (a `NO-SOURCE` warning is otherwise the expected, harmless result).

---

## 6. Fast-Track (small explorations)

For a quick check that fits in one session: research-value check ("does this improve the project?") → create folder → code immediately (must: runs, correct, goal documented; not needed: Roxygen, full tests, perfect style) → 2-3 lines in `SESSION_LOG.md` → decision point (keep / request promotion / archive). Kill switch at any point: archive with a one-line note. Exploration is inherently uncertain — abandoning is a normal outcome, not a failure.

---

## 7. Invariants (see `content-invariants.md`)

- **INV-18** — All computed output goes to `explorations/<slug>/output/…`; nothing writes directly to `manuscript/tables|figures/`.
- **INV-23** — Every file in `manuscript/tables|figures/` has an active `PROMOTIONS.md` row whose SHA-256 matches the file (`promote.py verify` passes).
- **INV-24** — Promotion is performed only by the PI via `/promote`; agents request, never promote.
