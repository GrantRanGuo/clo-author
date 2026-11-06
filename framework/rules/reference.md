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

Naming: `reference/papers/<bibkey>.pdf` where `<bibkey>` is the exact key in `Bibliography_base.bib`. One file per key. No loose, unkeyed PDFs — if it is worth storing, it is worth a bib entry.

---

## 2. Verification Tiers

| Tier | Which papers | Evidence required |
|---|---|---|
| **CORE** | Proximity 1–2 (competing / closely related), plus any paper whose **result, method, or estimate the manuscript relies on** | PDF on disk at `reference/papers/<bibkey>.pdf` + metadata match + ledger row |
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

- **Writer** — may `\cite{}` only keys that are in `Bibliography_base.bib` AND not `% UNVERIFIED`. CORE claims ("X shows that…", a borrowed estimate or method) require the PDF present.
- **librarian-critic** — spot-checks the ledger: every CORE row's PDF exists and its first page matches; deducts for missing tiers or unledgered proximity 1–2 papers.
- **`/tools validate-bib`** — beyond key consistency, reports: cited keys with no ledger row, CORE rows with missing PDFs, `% UNVERIFIED` keys cited in the manuscript.
- **Verifier (submission mode)** — FAIL if any cited key is `% UNVERIFIED` or any CORE row lacks its PDF.

---

## 5. Reading Large PDFs

Chunked-reading workflow (pdfinfo → split → read 5-page chunks): `framework/skills/discover/references/pdf-processing.md`. Applies to every large PDF, wherever it lives — `reference/`, `data/docs/` (codebooks, data manuals), referee reports, etc.

---

## 6. Own-Work Corpus and the Shared Style Guide

`reference/own-work/` in the **clo-author template repo** is the canonical corpus of the PI's prior papers. `/write style-guide` reads it and generates `framework/references/personal-style-guide.md`, which reaches every project via `/scaffold` (new projects) and `/tools upgrade` (existing ones). Per-project `reference/own-work/` starts empty — drop papers there only for a project-specific voice override.
