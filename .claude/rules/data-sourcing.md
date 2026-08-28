---
paths:
  - "data/**"
  - "scripts/**"
---

# Data Sourcing: Mirror-First, Read-Only Raw, Provenance Ledger

How data enters a project, where it may be read, and where it may be written. Companion to `language-policy.md` (who processes it) and `explorations.md` (where output goes).

---

## 1. Intake Question (project start)

At `/discover interview` or `/new-project` Step 0, the PI answers one question:

> **Where does the data come from?**
> **(a) In hand** — already available (mirror or files) → register in `data/SOURCES.md`, verify, skip discovery
> **(b) Discovery** — search needed → explorer pipeline (`/discover data`)
> **(c) Both** — register what exists, discover the rest

Default for this PI: **check the local data mirror first**; external discovery only for what the mirror lacks.

---

## 2. The Local Data Mirror (read-only)

- Configured in `.claude/state/data-mirror.json` (machine-specific, gitignored; `.example` ships): `root` = mirror path, `agent_hint` = name hint for the maintaining agent.
- The scaffolder symlinks it to **`data/mirror/`** → scripts use relative paths (`data/mirror/...`, INV-16 satisfied).
- **The mirror is never written to. Not one byte.** No edits, no renames, no "fixing" a file in place, no deletes. Hooks block writes into `data/mirror/` and the configured root.
- Read directly from `data/mirror/` in scripts — do **not** copy mirror files into the project (no duplication). Register each mirror path used in `data/SOURCES.md`.

**Requesting new mirror data:** the mirror is maintained by a standing Claude Code agent.
1. `ListAgents` → find the session matching `agent_hint`; confirm it exists.
2. `SendMessage` to it: dataset name, variables needed, period/frequency, preferred format, and that it is for this project.
3. Not reachable → save the request to `quality_reports/data_requests.md` and tell the PI. Never try to modify the mirror yourself.

---

## 3. Folder Roles

| Path | Role | Write policy |
|---|---|---|
| `data/mirror/` | symlink into the PI's mirror | **read-only** (hook-enforced) |
| `data/raw/` | non-mirror originals: manual downloads, restricted extracts, hand-collected files | append-only — files arrive once, are registered, never edited in place (Edit/Write blocked by hook) |
| `data/cleaned/` | processed, analysis-ready datasets built by scripts | the **only** editable data location; every file reproducible from mirror/raw by a script |
| `data/docs/` | codebooks, collection notes | editable |

A cleaned file nobody can regenerate is a defect: every `data/cleaned/` file must be traceable to a producing script and registered inputs.

---

## 4. Provenance Ledger: `data/SOURCES.md`

One row per source, appended at registration (intake or first use):

| source | origin | path / URL | acquired | sha256 (raw files) | license / access | note |
|---|---|---|---|---|---|---|

- `origin` ∈ mirror / download / restricted / manual
- Mirror sources: record the `data/mirror/`-relative path; hash optional (mirror agent owns integrity)
- `data/raw/` files: hash required — verify genuineness the same way `reference/` verifies papers
- Every input a script reads must have a row; the explorer and data-engineer append rows as part of their output; the verifier flags unregistered inputs

---

## 5. Gates

- **explorer** — checks `data/mirror/` (and `SOURCES.md`) before any web search; discovery reports say which needs are mirror-met vs external
- **data-engineer / coder** — read only registered sources; write only to `data/cleaned/` (data) and `explorations/<slug>/output/` (results)
- **coder-critic** — flags reads of unregistered paths and any write targeting `data/mirror|raw/`
- **verifier (submission)** — every `data/cleaned/` file has a producing script; every script input has a `SOURCES.md` row
