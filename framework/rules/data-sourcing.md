---
paths:
  - "data/**"
  - "scripts/**"
---

# Data Sourcing: Mirror-First, Read-Only Raw, Provenance Ledger

How data enters a project, where it may be read, and where it may be written. Companion to `language-policy.md` (who processes it) and `explorations.md` (where output goes).

---

## 1. Intake Question (project start)

At project intake, use the request and registered sources to identify the data situation. Ask only if it remains unclear and changes the next action:

> **Where does the data come from?**
> **(a) In hand** — already available (mirror or files) → register in `data/SOURCES.md`, verify, skip discovery
> **(b) Discovery** — search needed → explorer pipeline (`/discover data`)
> **(c) Both** — register what exists, discover the rest

Default for this PI: **check the local data mirror first**; external discovery only for what the mirror lacks.

---

## 2. The Local Data Mirror (read-only)

- A mirror is optional and configured locally. Check `.claude/state/data-mirror.json` when present (`root` and optional `agent_hint`). New scaffolds require explicit setup. Verify the project's `data/mirror/` path and that it resolves to the intended accessible root before reading. Report unavailable or mismatched configuration. An unavailable mirror leaves coverage unknown.
- **Never modify the mirror or existing raw inputs.** This applies regardless of hook coverage. Use project-relative mirror paths directly, register each source and avoid copies of mirror files.
- For additions, verify that a maintainer is reachable through the active host. Contact them only when authorized. Otherwise record the dataset, variables, period and format in `quality_reports/data_requests.md` when a local request is in scope.

---

## 3. Folder Roles

| Path | Role | Write policy |
|---|---|---|
| `data/mirror/` | configured access to the PI's mirror | **read-only** (trusted hooks check supported writes) |
| `data/raw/` | non-mirror originals: manual downloads, restricted extracts, hand-collected files | append-only — files arrive once, are registered, never edited in place (supported writes checked by trusted hooks) |
| `data/cleaned/` | processed, analysis-ready datasets built by scripts | the **only** editable data location; every file reproducible from mirror/raw by a script |
| `data/docs/` | codebooks, collection notes | editable |

A cleaned file nobody can regenerate is a defect: every `data/cleaned/` file must be traceable to a producing script and registered inputs.

---

## 4. Provenance Ledger: `data/SOURCES.md`

Append one row per external source version at registration. Preserve existing rows and access restrictions.

| source | origin | path | acquired | sha256 (raw files) | license / access | note | source URL |
|---|---|---|---|---|---|---|---|

- Distinguish acquisition type (`mirror`, `download`, `restricted` or `manual`), source locator, project-relative path, date and access terms. Record a mirror-relative path for mirror sources and a hash when available. For raw files, verify the required SHA-256 against the stored bytes. A hash alone cannot establish source identity.
- Supply `--origin download`, `--origin restricted` or `--origin manual` for new raw inputs. The helper stores the source URL separately. It also recognizes an explicit leading `origin=download`, `origin=restricted` or `origin=manual` in older descriptions. Missing acquisition information stays `unknown`. A URL alone cannot establish how data was obtained.
- Older tables may contain a URL in `origin`. Preserve those rows. The helper starts a new table when the schema changes. Register mirror sources directly without copying them to raw.
- For derived files, record the producing script, input versions and output identity. Follow the chain to registered external sources. Do not invent a new acquisition for each intermediate dataset.

---

## 5. Gates

- **explorer** — checks registered sources and mirror availability before external data discovery; discovery reports say which needs are mirror-met vs external
- **data-engineer / coder** — read only registered sources; write only to `data/cleaned/` (data) and `explorations/<slug>/output/` (results)
- **coder-critic** — flags unregistered external inputs, broken derivation chains and any analysis write targeting `data/mirror|raw/`
- **verifier (submission)** — trace each derived input to its producing script and registered sources. Verify access terms, original hashes where required and reproducible lineage

## Registering a new raw input

Use `scripts/ingest_raw.py add SOURCE RAW_RELATIVE_TARGET --source-id ID --source-url URL --origin TYPE --description TEXT --license TEXT` for an authorized new non-mirror input. It exclusively creates the target and appends its provenance/hash to `data/SOURCES.md`; existing raw files cannot be overwritten. Pass a physically resolved regular source path. See `framework/runtime/README.md` for operation and hook limits.
