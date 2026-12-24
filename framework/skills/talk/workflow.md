# Talk

Create, audit, or compile presentations (Beamer or Quarto RevealJS).

**Input:** `$ARGUMENTS` — mode and format/path.

---

## Modes

### `/talk create [format]` — Create Quarto RevealJS Talk (default)
### `/talk create [format] --beamer` — Create Beamer Talk

Generate a presentation from the paper or the requested approved outline under INV-20 and INV-21.

**Agents:** Storyteller (creator) → storyteller-critic (reviewer)

Use the requested speaking time, audience and Q&A arrangements first. `framework/skills/talk/templates/format-constraints.md` supplies defaults for missing details. Give the same time budget, audience, paper type and scope to both roles.

#### Workflow

**Step 1: Parse Arguments**

- **Format**: `job-market` | `seminar` | `short` | `lightning`
- Use the supplied paper or approved outline. Resolve project paths with `python3 scripts/project_layout.py show`.
- **Engine**: Quarto RevealJS (default) or Beamer (`--beamer`)
- Keep the named format even for an unusual duration. Infer an unspecified format from audience and time, falling back to a stated seminar default when both are absent.

**Step 2: Dispatch Storyteller**

Read the source and extract the applicable elements, including research question, identification strategy, main result, secondary results, robustness checks, key figures/tables, institutional background. Design narrative arc for the chosen format. Build the slide file with shared preamble if available.

The Storyteller follows these design principles:
- **One idea per slide** — never cram two concepts onto one frame
- **Figures over tables; tables in backup** — audiences absorb figures instantly; regression tables belong in backup slides where referees can inspect them during Q&A
- **Build tension** — motivation → question → method → findings → implications
- **Transition slides between major sections** — signal where the talk is going
- **Trace all claims** to the paper or, for an outline-only talk, the approved outline and its supporting evidence. Disclose missing checks.

Save the requested deck in the configured talks directory as `[format]_talk.tex` for Beamer, or under the manuscript directory as `quarto/[format]_talk.qmd` for Quarto, unless a project location is specified. Use the corresponding scaffold for a new deck. Keep the project's preamble, theme and bibliography conventions when extending a deck.

When creating or revising a paper-based talk, follow the headline criteria in `framework/skills/write/templates/claim-source-map.md`. The coordinator reuses the paper's claim ID or assigns one to the existing entry when the talk first repeats a headline finding. Link the source and relevant paper locations in that same map. Give the Storyteller the ID and approved evidence. The Storyteller returns the slide locations, units, precision and displayed values, including backups. The coordinator updates or retires affected locations without changing the paper. Keep outline-only talks under INV-20 and INV-21.

**Add the actual sources and exhibits**

1. Both scaffolds start without external exhibits or citations. From the project root run `python3 scripts/project_layout.py show --relative-to "manuscript/quarto"`, substituting the actual existing deck directory. Use the returned `bibliography` and `figures` paths from that directory. Check each file, citation key and supporting source. Follow the promotion ledger for manuscript results. A missing required asset remains pending.
2. In Quarto, use `theme: [default, "custom.scss"]` when the scaffold stylesheet is present beside the source, or use the project's theme. Enable the commented `bibliography` line, citation and References heading when citing. Specify `csl` only for an available style required by the project or venue. Replace the commented image with a verified browser-readable exhibit. Keep angle brackets around paths with spaces, as in `![Description](<../figures/Chart one.png>)`.
3. In Beamer, the commented commands illustrate a figure and biblatex with Biber. Enable only the applicable commands, using the project's citation setup and verified keys. Keep paths with spaces inside braces. Adapt the examples to the paper type and remove unused placeholders. Compile as below.

**Step 3: Dispatch Storyteller-Critic**

Use all six categories in `framework/skills/review/templates/talk-review-6-categories.md`, including paper-type coherence. Check pacing against the requested speaking time, separating backup slides and discussion. Distinguish estimated pacing from observed rehearsal time.

The talk score is advisory to the paper aggregate. Required checks still govern talk completion. Save the report to `quality_reports/[format]_talk_review.md`, using a distinct revision path to preserve any previous report. The coordinator can cite the completed review for the actual deck revision and scope.

**Step 4: Fix Critical Issues**

If the storyteller-critic finds Critical issues (compilation failures, unsupported content):
1. Re-dispatch Storyteller with specific fixes (use the nonconvergence protocol in `framework/rules/agents.md`)
2. Re-run storyteller-critic to verify

**Step 5: Present Results**

Report to the user:
1. Generated file path
2. Slide count and format compliance
3. Storyteller-critic score and any unresolved talk checks
4. TODO items (missing figures, tables not yet generated)

---

### `/talk audit [file]` — Visual Audit

Check existing slides for layout issues.

Run visual quality checks:
- Text overflow on any slide
- Font sizes (>= 10pt for projection)
- Table readability
- Figure sizing and labels
- Consistent formatting
- Overfull hbox warnings

---

### `/talk compile [file]` — Compile Talk

For Beamer run `python3 scripts/project_layout.py compile --talks --file "Talk draft.tex"` from the project root with the actual filename relative to the configured talks directory. For Quarto run `quarto render "Talk draft.qmd"` from the actual source directory with the project's configuration. Record exit status, log and produced file. Check the final PDF or HTML for unresolved citations, missing figures and theme assets even if the command succeeded. Record any unavailable build as pending. A compile or audit request alone leaves sources unchanged.

---

## Bundled Resources

| Resource | Path | What It Contains |
|----------|------|-----------------|
| Narrative arcs | `framework/skills/talk/templates/narrative-arcs.md` | Paper-type-specific story structures (reduced-form, structural, theory+empirics, descriptive) with pacing and audience calibration |
| Format constraints | `framework/skills/talk/templates/format-constraints.md` | Slide counts, durations, per-format rules for all 4 formats |
| Quarto scaffold | `framework/skills/talk/templates/quarto-scaffold.qmd` | RevealJS skeleton with YAML config, section dividers, figure/equation slots (default) |
| Beamer scaffold | `framework/skills/talk/templates/beamer-scaffold.tex` | Minimal Beamer skeleton with standard sections (use with `--beamer`) |
| Slide design | `framework/skills/talk/references/slide-design-principles.md` | Visual design principles: font sizes, colors, builds, rhythm |
| Gotchas | `framework/skills/talk/gotchas.md` | Known failure points and edge cases |

The Storyteller loads the selected format and engine resources when needed. Adapt the narrative arc to the audience and time budget.

---

## Principles

- **Source fidelity.** Apply INV-20 and INV-21 to the stated source.
- **Figures over tables.** Audiences absorb figures instantly. Put regression tables in backup slides for Q&A.
- **Less is more.** Especially for short and lightning formats — ruthlessly cut.
- **One idea per slide.** If you need a second point, make a second slide.
- **Audience calibration.** Job market = demonstrate rigor and command of the literature. Seminar = sell the interesting result. Short = method and key finding. Lightning = sell the idea in one breath.
- **Scoped readiness.** Talk scores are advisory to the paper aggregate; unresolved critical talk defects still block declaring the talk complete.
- **Creation review.** Storyteller creates and storyteller-critic independently reviews the deck.
