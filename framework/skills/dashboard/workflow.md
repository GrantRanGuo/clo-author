# Dashboard

Generate or refresh `project_dashboard.html` — a single scrollable HTML page with everything about the project.

**Input:** `$ARGUMENTS` — optional subcommand.

---

## Subcommands

### `/dashboard` or `/dashboard refresh` — Generate the current preview

Run the shared CLI from the project root and return the path it prints.

```sh
python3 scripts/generate_dashboard.py
```

On first use the CLI creates `project_dashboard.html`. An existing dashboard, including an older generated page or an edited preview, stays intact. If the current rendering differs, the CLI publishes `project_dashboard.preview.html` or the next available numbered preview. It reuses matching content. With an explicit `--output`, a different existing file is refused. Use a new filename for a separate deliverable.

The preview reads project metadata, manuscript sections, local raw and cleaned file inventories, scripts, current reports and plans. It skips the data mirror and symbolic links. Preserve authored research sections, layout and changelog entries by leaving the original page in place. Do not use shell redirection, a forced rebuild or manual replacement to refresh a dashboard.

### `/dashboard create` — Create a dashboard

Use the same protected CLI for the operational page. When the user requests authored research sections, use their approved research question, design and contributions in a new file. Keep any existing authored or generated page intact.

### `/dashboard add-changelog TITLE` — Append a changelog entry

For an explicitly requested changelog edit, append only the new entry to the selected authored dashboard. Preserve the existing HTML and changelog history. Ask for any missing content:
- Tag type (data/design/code/paper/infra/review)
- Bullet points describing what happened

---

## Sections in an authored research dashboard

| # | Section | Nav ID | Content |
|---|---------|--------|---------|
| 1 | Overview | `#overview` | Question, causal chain, contributions, risk matrix |
| 2 | Data | `#data` | Role inventory + file-level tables with sizes |
| 3 | Identification | `#identification` | IV/design, specifications, threats, fallback |
| 4 | Literature | `#literature` | Positioning, proximity, gaps |
| 5 | Code | `#code` | Scripts list with run status |
| 6 | Quality | `#quality` | Component scores and gate status |
| 7 | History | `#history` | Timeline of quality reports |
| 8 | Plans | `#plans` | Active plans (DRAFT/APPROVED/COMPLETED) |
| 9 | Paper | `#paper` | Figures/tables plan, word allocation |
| 10 | Changelog | `#changelog` | Reverse-chronological milestone log |

---

## Data Section Order

File-level detail sections **must follow the same order as the master inventory table**. The master inventory defines the canonical order by role:

1. **TREATMENT** — the shock/exposure variable
2. **IV components** — instruments (soil, wind, etc.)
3. **OUTCOME 1** — primary outcome
4. **OUTCOME 2** — secondary outcome
5. **MECHANISM** — intermediate channel variables
6. **CROSSWALK** — boundary harmonization files
7. **APPENDIX** — supplementary/heterogeneity data

When preparing an authored inventory, emit file-level subsections in this order. The sub-nav links must match.

---

## Data Status Labels

The generated inventory reports observed files under `data/raw/` and `data/cleaned/`. Counts describe files, including partial scans. Missing or inaccessible directories have unknown coverage. Only use an access or analysis-readiness label when a project record explicitly supports it.

The scorecard preserves recorded component states, including pending, failed, stale and not applicable. A missing score is unknown. A high aggregate alone cannot establish a passing gate. Link back to the selected project report.

---

## Design System

Use the clo-author HTML design system:
- CSS variables for colors (supports dark mode via `prefers-color-scheme` + manual toggle)
- Sticky main nav at top with smooth scroll
- Section sub-navs where data has many subsections
- Pills for status badges
- Cards for key items (bordered-left with accent color)
- `report-table` for structured data
- Monospace for file paths and dates
- Serif for section titles
- Footer: "Generated YYYY-MM-DD by clo-author"

---

## Rules

1. Each preview is a self-contained HTML file. Share the returned path.
2. Refresh through the CLI. Keep all existing authored and generated files intact.
3. Changelog edits require a specific request and are append-only.
4. Use project evidence for status labels and scope the claim to what was checked.
