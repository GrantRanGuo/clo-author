# Figure Standards

Apply these standards to publication-bound figures in any language. For R implementation examples, load `framework/skills/analyze/references/r-output.md` only when using R. A requested diagnostic plot can be simpler, but its labels and data must still be accurate.

## Content and evidence

- Put manuscript titles and explanatory notes in LaTeX captions. Keep axes, units, legend labels, and panel identifiers in the figure. Describe what is shown, how to read it, and the data source in the caption.
- Use human-readable, sentence-case labels with units; avoid raw code names. Identify reference lines, treatment onset, omitted or normalization periods, and the meaning of intervals.
- Plot verified data or estimates. Preserve the producing script and reusable figure data under the exploration output. Do not infer parallel trends or identification merely because pre-treatment estimates are insignificant.
- Use descriptive names such as `fig_event_study_main.pdf` and respect the output organization in `PROJECT.md`.

## Appearance

Use consistent fonts that remain readable at the final displayed size. Paper figures should match the manuscript's serif font; slides may need larger labels. Prefer a white or transparent background, minimal gridlines, and a legend placed where it does not cover data.

Use a colorblind-friendly palette and distinguish series in grayscale through line type or marker shape. Never rely solely on red/green contrast. For annual panels with about 20 years or fewer, show each year if labels fit; thin ticks when necessary for readability.

Set explicit width and height for the intended target. Common manuscript defaults are a single panel at `0.8\textwidth` and two side-by-side panels at `0.48\textwidth` each; inspect at the rendered size rather than treating these as fixed requirements. Multi-panel labels identify subfigures without duplicating the overall caption.

## Common plots

| Plot | Information to preserve |
|---|---|
| Event study | Event time, omitted period, treatment timing, coefficient uncertainty, and zero reference |
| Coefficients | Outcome or parameter labels, estimate scale, confidence level, and comparison/reference value |
| RDD | Running-variable units, cutoff, binned or fitted series definitions, and displayed bandwidth |
| Distribution | Units, sample definition, bin or smoothing choice when consequential |
| Map | Geographic unit, boundaries, legend scale, and source/vintage |

## Export and inspection

Write vector PDF for manuscript plots; use PNG for raster content. Produce extra slide or web formats only when needed by the requested deliverable. Avoid lossy JPEG for plots and text. Check legibility, clipping, font rendering, and grayscale differentiation in the actual export.

Save to `explorations/<slug>/output/figures/`; a candidate manuscript figure requires specific PI-authorized promotion and ledger/hash traceability under `framework/rules/explorations.md`. The writer then adds the caption and source note. Figures are not exempt from evidence checks because they render successfully.
