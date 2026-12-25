---
paths:
  - "explorations/**"
  - "manuscript/tables/**"
  - "manuscript/figures/**"
  - "manuscript/PROMOTIONS.md"
---

# Explorations and Promotion: The Record vs. The Claim

The manuscript paths below illustrate the defaults. Shared promotion and protection functions use the configured paths in project-owned `project-layout.json`; see `framework/project-layout.md`. Logical `tables/` and `figures/` promotion targets map to the configured result directories.

**Explorations are the record; the manuscript is the claim.**

Everything computed during the research process lives in `explorations/` and is kept (archived, never deleted). Nothing enters `manuscript/tables/` or `manuscript/figures/` except by explicit **promotion by the PI** of a specific artifact. Agents produce and request; the PI authorizes the specific promotion, which the coordinating assistant may execute through the promotion workflow. This keeps the manuscript free of orphans, makes provenance mechanical, and lets analysis churn without destabilising the paper.

---

## 1. Layout

```
explorations/
├── README.md                     # Index: one line per exploration + status
├── <slug>/                       # One folder per line of inquiry (kebab-case; the /analyze
│   │                             #   pipeline uses e.g. main-analysis, robustness-clustering)
│   ├── README.md                 # Goal, status, findings and any manuscript candidates
│   ├── SESSION_LOG.md            # 2-3 lines per working session
│   ├── python/ | stata/          # Preparation and estimation for this exploration
│   ├── R/ | julia/               # R supplements, Julia only when requested
│   ├── output/
│   │   ├── tables/               # bare tabular .tex (INV-13)
│   │   ├── figures/              # .pdf (+ .png for slides)
│   │   ├── objects/              # e.g. Stata .ster files and figure data
│   │   └── logs/                 # Run logs, including Stata output
│   └── results_summary.md        # When the analysis produces estimates (see §5)
└── ARCHIVE/
    ├── completed_<slug>/         # Results promoted or question answered
    └── abandoned_<slug>/         # Stopped; README says why (templates/archive-readme.md)

manuscript/
├── PROMOTIONS.md                 # The ledger — one row per promotion/revocation (§3)
├── tables/                       # ONLY promoted files
└── figures/                      # ONLY promoted files
```

**Output Organization** (`PROJECT.md`: by-script / by-purpose) applies *inside* `output/tables|figures/` and to the promoted target path — e.g. `output/figures/estimation/coefplot_main.pdf` → `manuscript/figures/estimation/coefplot_main.pdf`.

---

## 2. Ownership Matrix

| Path | Coder / Data-engineer | Writer / Storyteller | Critics / Referees / Verifier | PI |
|---|---|---|---|---|
| `explorations/<slug>/**` | create, edit, run | read | read | anything |
| `explorations/ARCHIVE/**` | move into (with README) | read | read | anything |
| `manuscript/tables/**`, `manuscript/figures/**` | **never write** | **never write**; read promoted files | read; verifier runs `promote.py verify` | via `/promote` only |
| `manuscript/PROMOTIONS.md` | never | never | read | via the explicitly authorized `/promote` operation only |

Enforcement combines this rule, the active host's trusted hooks backed by `framework/runtime/`, and native sandbox controls. Shared guards cover native file edits and a bounded set of shell writes; they are not a complete shell security boundary. The verifier checks ledger integrity and submission provenance. See `framework/runtime/README.md` for actual coverage.

Scripts that write directly to `manuscript/tables|figures/` are a **coder-critic Critical** finding (INV-18).

---

## 3. Promotion Protocol (copy + hash)

Promotion is a **copy**, not a link: the manuscript holds its own frozen file so the paper cannot change under the writer's feet. The ledger records the file's SHA-256 so drift is detected, not silent.

```
/promote <source> --reason "..." [--as tables/...|figures/...] [--script <path>]
/promote correct <target> --source <source> --script <path> --reason "..."
/promote revoke <target> [--reason "..."]
/promote verify            # ledger <-> files <-> sources
/promote list
```
(`/promote` wraps `python3 scripts/promote.py`; the skill is user-invocable only.)

**What `add` does**
1. Refuses unless `<source>` is under `explorations/`
2. Copies to `manuscript/<target>` (default `tables/<basename>` for `.tex`, `figures/<basename>` for images)
3. Requires `--force` to replace different output. An identical retry is a no-op only when source, script and hashes still agree. A replacement never inherits an earlier script.
4. Appends the date, status, target, source, script, commit, result SHA-256, reason and script SHA-256 to `manuscript/PROMOTIONS.md`. A supplied producer must be an existing regular file under `scripts/` or `explorations/`.

**What `correct` does** — with specific PI authorization, append a superseding active row for a verified attribution correction. The active target and proposed source must both match the recorded result hash. Check the producing run before recording the script. The operation leaves manuscript bytes and prior ledger entries intact. Neither a changed script nor a warning authorizes a correction.

**What `revoke` does** — deletes the manuscript file, appends a `revoked` row (history is never erased).

**What `verify` does** — missing, modified and unledgered manuscript files fail. Missing or stale sources, missing producers, absent or changed script hashes, and producers outside `scripts/` generate warnings. Ordinary verification permits exploratory work. Submission uses `verify --strict`, which also fails on warnings. Legacy rows remain readable and have no script hash until a separately authorized correction supplies one.

A matching hash confirms that the script's current bytes match those recorded at registration. At submission the verifier also checks the run record, input versions and independent reproduction against the approved result. Missing execution evidence leaves that check pending.

**Who authorizes promotion.** The PI explicitly chooses the result and operation. The coordinating assistant may execute that authorized `/promote` request. A proposal, passing review or stale-source warning grants no authority to copy or replace a result.

### Stata reminder at promotion

When proposing a table or figure based on Stata estimates, and when reporting a successful copy or replacement, remind the PI to **clean up a separate replication do-file and request B1 to verify unchanged results**. Include Stata estimates passed through a wrapper or rendered by another language. Use the run record to identify the producer. If its role is unclear, make the reminder conditional. Skip it for known non-Stata results.

- **Keep the original.** Preserve the actual producing code at its recorded path, the input versions, attempt history, native estimates, sample keys and exports. Keep the original evidence available even after the code graduates.
- **Prepare a separate copy when requested.** Follow the [Stata standard](../references/coding-standards-stata.md). Organize the code by exhibit and column. Move repeated setup into shared helpers where useful. Omit unrelated exploratory branches only from the copy. Preserve the design, sample rules, project conventions and B1 evidence capture.
- **Check the copy on explicit request.** Use [B1](../skills/tools/references/stata-reproduce.md) (`tools stata-reproduce`) on isolated copies of the original and cleaned programs with identical inputs. Specify the promoted models and exports in advance. Compare actual sample keys, coefficients, standard errors, full covariance matrices and the exported exhibit with its labels, units and column order. Relate the baseline run to the approved result. A match covers only the declared evidence.

Keep one short note with the proposal in the exploration README or results summary. Name the original and the clean copy (or mark it pending). Give the B1 status as **not run**, **incomplete**, **different** or **match**, with scope and report path when available. Only claim unchanged results for a documented match covering these versions and the approved exhibit. Report discrepancies or missing evidence.

This reminder is advisory. Proceed with an authorized promotion even if cleanup or B1 is pending. Promotion does not trigger a rewrite or a comparison. `promote.py verify` checks file integrity and cannot establish B1 equivalence. A match grants no authority to replace a result or change the producer recorded in the ledger.

---

## 4. Code: Graduation Is Separate from Promotion

Two different events, deliberately decoupled:

| | Result promotion | Code graduation |
|---|---|---|
| What moves | a table/figure → `manuscript/` | a script → `scripts/<lang>/` (numbered pipeline) |
| Trigger | PI decision (`/promote`) | artifact readiness under `quality.md`, relevant checks pass, replicates within tolerance |
| Recorded in | `PROMOTIONS.md` | exploration README ("graduated to `scripts/stata/05_robustness.do`") |

- The orchestrated pipeline (`/analyze`) may write its scripts straight into `scripts/<lang>/` (numbered, master-runner layout) **but their outputs still go to `explorations/<slug>/output/`**.
- Ad-hoc explorations keep code in `explorations/<slug>/<lang>/` until it graduates. Follow `framework/rules/language-policy.md` for language choices and number pipeline scripts by run order across languages.
- **At submission** the verifier requires that the `script` recorded for every active promotion lives under `scripts/` — a promoted result whose only producer is still inside an exploration is not replication-ready.

---

## 5. Lifecycle and Agent Duties

1. **Create** — `mkdir -p explorations/<slug>/{output/tables,output/figures,output/objects}`; README from `templates/exploration-readme.md`; add a line to `explorations/README.md`.
2. **Develop** — use checks appropriate to the exploration and record uncertainty; do not invent a lower self-score gate. Research acceptance and code graduation use `quality.md`. Small explorations use §6 and concise task records.
3. **Report** — Record the work performed, output paths, review status and unresolved issues. Apply each condition independently.

   - For inspection or cleaning, report the relevant diagnostics and enough detail to reproduce the work. For a merge check, include join cardinality and unmatched counts.
   - When analysis produces estimates, write `results_summary.md` even if the findings stay exploratory. Use `framework/skills/analyze/templates/results-summary.md` for estimates, uncertainty, sample sizes, diagnostics, robustness and **Result Sanity Checks**. Report open material warnings beside the affected findings. Mark required work that has yet to run as pending.
   - Link the history of substantive estimation attempts, including nulls, failed runs and reporting decisions, under `framework/skills/analyze/references/specification-history.md`. Reconcile required and attempted specifications with the available evidence. State any limits to coverage.
   - Include a Promotion Request table only for manuscript candidates. A descriptive figure can qualify without estimation. Use the exploration README or the results summary to record the proposal once. For Stata estimates include the cleanup and B1 reminder in §3.

   | Candidate (path under output/) | Proposed target | Producing script | Why it belongs in the paper |
   |---|---|---|---|

   Check the applicable manuscript standards (INV-1..13) before proposing an artifact. Promotion preserves its formatting.
4. **Decide (PI)** — Only the PI can authorize promotion of a specific candidate under §3. Leave unselected results in the exploration.
5. **Write** — Trace numerical findings to their approved promoted evidence and use the results summary for estimates. See `permissions.md` and INV-22 for the evidence each claim needs.
6. **Close** — record completion/abandonment in the exploration README. Preserve paths referenced by active promotions; do not move their sources or manually edit the ledger. An exploration with no active dependent promotion may be archived with its history and outcome note. Missing-source warnings remain unresolved provenance at submission.

---

## 6. Fast-Track (small explorations)

For a one-session check, document the goal, run the relevant checks and record the outcome in 2–3 lines in `SESSION_LOG.md`. A short record can cover the diagnostics and reproduction steps. Follow §5 for estimates, manuscript candidates and closing the exploration. Retain any required independent review and preserve paths used by active promotions.

---

## 7. Invariants (see `content-invariants.md`)

- **INV-18** — All computed output goes to `explorations/<slug>/output/…`; nothing writes directly to `manuscript/tables|figures/`.
- **INV-23** — Every file in `manuscript/tables|figures/` has an active `PROMOTIONS.md` row whose SHA-256 matches the file (`promote.py verify` passes).
- **INV-24** — The PI authorizes specific promotion; the coordinating assistant executes only that request through `/promote`, preserving the ledger.
