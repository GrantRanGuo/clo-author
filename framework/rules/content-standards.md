---
paths:
  - "**/*.R"
  - "**/*.py"
  - "**/*.jl"
  - "**/*.do"
  - "**/*.tex"
  - "manuscript/tables/**"
  - "manuscript/figures/**"
  - "reference/**"
  - "explorations/**"
---

# Content Standards

Apply the standards for the artifact being produced. A file inspection, cleaning task, or infrastructure edit does not require an unrelated publication table, figure, or manuscript build. `content-invariants.md` retains the applicable evidence and format requirements; journal and project customizations refine the defaults.

## Journal of Finance prose

Use Journal of Finance (JF) style for unspecified manuscript prose. Follow the user's directions and applicable project and venue requirements first. Apply a populated personal guide where it speaks to the passage. When extending or editing a draft, preserve its established voice and notation. An empty guide or a template, including its example text, supplies no author preferences.

- Open with the economic question and what is at stake. Explain who makes the decision, what constraint matters and how the answer changes our understanding. State the main contribution early.
- Give each paragraph one purpose. Use concrete subjects and verbs. Write for a broad finance audience, explaining institutional details that drive the argument. In other fields, use the field's own terms and audience.
- In empirical work, make the comparison clear. Explain what identifies a causal effect when claiming one. Interpret supported magnitudes in meaningful units, over the relevant horizon and against a defensible benchmark. Keep uncertainty and alternative explanations visible.
- In theory, introduce the players, timing and information before the notation. Follow the formal result with the economic intuition and the assumptions it depends on.

This is a house preference for exposition. It sets no target journal, submission format, citation system, personal calibration or scoring criterion. Use `working-paper-format.md` for layout and formatting.

## Tables

Generated table files contain bare `tabular`, with no float wrapper, caption, or notes. The manuscript adds those around the promoted fragment. Use booktabs rules, no vertical lines, human-readable variable labels, and clearly defined uncertainty and sample information. Hand-written manuscript tables may use `talltblr` with its caption and note keys.

For coefficients, place standard errors in parentheses below estimates and identify the uncertainty method in the notes. Follow the target journal's significance convention. Load `framework/skills/analyze/references/table-standards.md` for coefficient display, panels, descriptive/balance tables, naming, and full examples. R package examples are in `framework/skills/analyze/references/r-output.md` and apply only to R work.

## Figures

Keep axes, units, legends, and panel labels in the graphic; manuscript figure titles, explanations, and sources belong in LaTeX captions. Use readable fonts, accessible palettes, and distinguish series in grayscale. Export vector PDF for plots and PNG for raster content; inspect the actual affected export.

Load `framework/skills/analyze/references/figure-standards.md` for dimensions, labels, uncertainty, and plot-specific requirements. Its principles apply to any plotting language. A request for a figure does not select R or override `language-policy.md`.

## Provenance and promotion

Computed tables, figures, objects, and logs belong in `explorations/<slug>/output/`, organized according to `PROJECT.md`. Reusable cleaned data and codebooks use the preparation locations in `language-policy.md`. Keep a reproducible connection from source and script to output; never fabricate values to fill a template.

Use `framework/rules/explorations.md` for the PI-authorized promotion of specific results and ledger/hash traceability. Formatting and successful rendering do not establish research validity or grant promotion permission.

## PDF reading and citations

For chunked PDF reading, load `framework/skills/discover/references/pdf-processing.md` when relevant. For paper storage, naming, and citation verification, use `framework/rules/reference.md`. Do not load these resources solely because another task uses a plotting library that exports PDF.
