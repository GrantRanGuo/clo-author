---
paths:
  - "reference/**"
  - "data/docs/**"
  - "Bibliography_base.bib"
---

# Reference Folder: Source Documents and Citation Verification

`reference/` holds every human- or agent-supplied source document, split by purpose so agents know which corpus they are reading. Its most important job: **prove that the papers we rely on are genuine** — every important citation has a real, on-disk copy tied to its BibTeX key.

---

## 1. Layout

```
reference/
├── VERIFICATION.md      # Ledger: one row per verified citation (§3)
├── papers/              # Cited literature — PDFs named by BibTeX key: <bibkey>.pdf
│   └── Angrist2009_mostly_harmless.pdf
├── slides/              # Supporting slide decks (talks by others, methodology decks)
└── own-work/            # PI's prior papers (.tex/.pdf) — corpus for /write style-guide
```

Not here:
- **Data documentation** → `data/docs/` (codebooks, collection notes; lives with the data)
- **Notes, outlines, research specs** → `quality_reports/` (specs/, plans/; results and discoveries)
- **Analysis output** → `explorations/` (see `explorations.md`)

Naming: `reference/papers/<bibkey>.pdf` where `<bibkey>` is the exact key in the configured bibliography or the discovery export before integration. One file per key. No loose, unkeyed PDFs — if it is worth storing, it is worth a bib entry.

---

## 2. Verification Tiers

### Proximity convention for new records

Write the number and label together, for example `1 — Direct competitor`. The number measures distance from the research question. Use these categories consistently across annotations and reviews.

| Rank | Label | Meaning |
|---|---|---|
| 1 | Direct competitor | Same question and similar approach |
| 2 | Closely related | Same question with a different method or setting |
| 3 | Related | Overlapping topic with a different question |
| 4 | Background | Theory, method or institutional context |
| 5 | Tangential | Peripheral framing |

Older lists may use the reverse scale. Preserve original values and labels. Use the recorded convention or an unambiguous legend before interpreting a legacy number. If the convention is unknown, flag the rank as unresolved and assess the paper directly from its content and use. Never silently invert a score or downgrade verification from an ambiguous number.

### Evidence required

| Tier | Which papers | Evidence required |
|---|---|---|
| **CORE** | Direct competitor or closely related (1–2 on the new scale), plus **any relied-upon result, method or estimate at any rank** | PDF on disk at `reference/papers/<bibkey>.pdf` + metadata match + ledger row |
| **STANDARD** | Everything else cited | DOI or stable URL resolves; title/authors/year/journal match the bib entry |
| **UNVERIFIED** | Could not be confirmed | `% UNVERIFIED` comment on the bib entry; **may not be cited in the manuscript** |

The librarian assigns tiers when building the bibliography; the PI can promote any paper to CORE ("we lean on this").

---

## 3. Verification Protocol and Ledger

To verify a paper (librarian's job at `/discover lit`; anyone adding a citation later inherits it):

1. Resolve the DOI (or publisher/repository URL) and confirm title, authors, year, venue match the bib entry exactly — a working paper later published is cited in its published version.
2. CORE only: obtain the PDF, open it, confirm first page matches the metadata, save as `reference/papers/<bibkey>.pdf`. Zotero users: the Zotero MCP / `/gs-export` can fetch metadata and PDFs — still confirm the first page.
3. Append a row to `reference/VERIFICATION.md`:

```markdown
| bibkey | tier | venue/year | evidence (DOI or URL) | pdf | date | note |
|---|---|---|---|---|---|---|
| Angrist2009_mostly_harmless | CORE | Princeton UP 2009 | ISBN 9780691120355 | papers/Angrist2009_mostly_harmless.pdf | 2026-08-17 | book, ch.4 relied on |
```

A bib entry with no ledger row and no `% UNVERIFIED` mark is treated as unverified.

**Never fabricate.** If a paper cannot be confirmed, mark `% UNVERIFIED` and tell the PI. Do not guess DOIs, page numbers, or venues.

---

## 4. Gates

- **Writer** — may `\cite{}` only verified keys in the configured manuscript bibliography (`python3 scripts/project_layout.py show`). Check the ledger. An entry in a discovery export alone is insufficient. CORE claims ("X shows that…", a borrowed estimate or method) require the PDF present.
- **librarian-critic** — spot-checks the ledger: check CORE coverage using the categories and actual reliance, verify PDFs and metadata, and flag missing evidence. Keep legacy ranks unresolved if their meaning is unknown.
- **`/tools validate-bib`** — beyond key consistency, reports: cited keys with no ledger row, CORE rows with missing PDFs, `% UNVERIFIED` keys cited in the manuscript.
- **Verifier (submission mode)** — FAIL if any cited key is `% UNVERIFIED` or any CORE row lacks its PDF.

---

## 5. Reading Large PDFs

Follow `framework/skills/discover/references/pdf-processing.md` for papers, manuals and referee reports. Read directly where possible. Use targeted temporary extracts only where tools require them. Preserve requested coverage, page locators and any unresolved gaps.

---

## 6. Own-Work Corpus and the Shared Style Guide

For `/write style-guide` use the authorized corpus, defaulting to `reference/own-work/` in the current project. Keep `framework/references/personal-style-guide.md` project-specific. When optional calibration is unavailable, preserve the manuscript's voice and use the prose default in `framework/rules/content-standards.md` for gaps. See `framework/skills/write/workflow.md` for extraction and exact calibration.
