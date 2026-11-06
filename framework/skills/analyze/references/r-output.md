# R Output Examples

Load this reference only when producing tables or figures in R. Shared formatting requirements are in `table-standards.md` and `figure-standards.md`; R examples do not select R for preparation or estimation.

Use the installed package version's supported export interface and inspect the generated artifact. Package defaults can add wrappers, titles, or notes; verify that table files contain a bare `tabular` and figures follow the manuscript conventions. Save reusable R objects in the exploration's `output/objects/`; no other language needs R serialization.

## Table packages and examples


**Primary: `modelsummary`**

```r
library(modelsummary)

modelsummary(
  models,
  output   = "latex_tabular",  # bare tabular, no wrapper
  stars    = c("*" = 0.10, "**" = 0.05, "***" = 0.01),  # set FALSE for AEA journals
  coef_rename = c(
    "treatment"  = "Treatment",
    "log_income" = "Log income"
  ),
  gof_map = c("nobs", "r.squared", "adj.r.squared"),
  escape  = FALSE
)
```

**Alternative: `fixest::etable`**

```r
fixest::etable(
  models,
  tex      = TRUE,
  style.tex = style.tex(
    main     = "aer",
    depvar.title = "",
    fixef.title  = "",
    yesNo    = c("Yes", "No")
  ),
  se.below = TRUE,
  signif.code = c("***" = 0.01, "**" = 0.05, "*" = 0.10)  # omit for AEA journals
)
```

**For summary / descriptive tables: `kableExtra`**

```r
library(kableExtra)

kbl(df, format = "latex", booktabs = TRUE, escape = FALSE,
    align = c("l", rep("c", ncol(df) - 1))) |>
  kable_styling(latex_options = "hold_position")
```


## Figure examples


Set serif fonts to match the paper's body text:

```r
theme_paper <- theme_minimal(base_family = "serif", base_size = 11) +
  theme(
    panel.grid.minor = element_blank(),
    legend.position  = "bottom",
    plot.title       = element_blank(),  # No titles -- INV-12
    plot.subtitle    = element_blank()
  )

theme_set(theme_paper)
```

---

## Axis Labels

- **Show all years on the x-axis** when the panel spans ~20 years or fewer:
  ```r
  scale_x_continuous(breaks = min_year:max_year)
  ```
  Only thin out labels when they overlap (roughly >20 ticks).

- **Human-readable labels:**
  - "Log Wages (2010 USD)" not "ln_wage_deflated"
  - "Share of Female Workers" not "pct_female"
  - Include units where applicable

---

## Color

- **Colorblind-friendly palettes** -- use `scale_color_brewer(palette = "Set2")`, `viridis`, or similar
- **Never rely on red/green contrast alone**
- **Color-independent design** -- figures must be readable in grayscale:
  - Combine color with shape (`shape` aesthetic)
  - Combine color with linetype (`linetype` aesthetic)
  - Series remain distinguishable without color

Recommended palettes:
```r
# Option 1: ColorBrewer
scale_color_brewer(palette = "Set2")

# Option 2: Viridis (perceptually uniform)
scale_color_viridis_d()

# Option 3: Manual (maximum control)
scale_color_manual(values = c("#1b9e77", "#d95f02", "#7570b3"))
```

---

## Figure Width

- **Single-panel:** `width=0.8\textwidth` in LaTeX, `width = 6, height = 4` in ggsave
- **Side-by-side panels:** `width=0.48\textwidth` each in LaTeX
- **Full-width landscape:** use `\begin{landscape}` environment

In R:
```r
ggsave(
  file.path(EXPL, "figures", "fig_event_study.pdf"),   # EXPL = explorations/<slug>/output
  plot = p,
  width = 6,
  height = 4,
  device = cairo_pdf  # Better font embedding
)
```

---

## Common Figure Types

### Event Study Plot
```r
ggplot(es_data, aes(x = relative_time, y = estimate)) +
  geom_point(size = 2) +
  geom_errorbar(aes(ymin = ci_lower, ymax = ci_upper), width = 0.2) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "gray50") +
  geom_vline(xintercept = -0.5, linetype = "dotted", color = "gray50") +
  labs(x = "Periods Relative to Treatment", y = "Estimated Effect") +
  theme_paper
```

### Coefficient Plot
```r
library(modelsummary)
modelplot(models, coef_omit = "Intercept") +
  geom_vline(xintercept = 0, linetype = "dashed") +
  theme_paper
```

### RDD Plot
```r
rdplot(y = df$outcome, x = df$running_var, c = cutoff,
       x.label = "Running Variable", y.label = "Outcome")
```

---

## Export

```r
# PDF for LaTeX inclusion (vector graphics)
ggsave(
  file.path(EXPL, "figures", "fig_main.pdf"),
  plot = p,
  width = 6, height = 4
)

# PNG only for raster content
ggsave(
  file.path(EXPL, "figures", "map_treatment.png"),
  plot = p_map,
  width = 8, height = 6, dpi = 300
)
```


## R-specific pitfalls

- Check table dimensions and coefficient names against the fitted object after renaming; a mismatched key can omit a coefficient. Inspect the final fragment for wrappers and notes.
- Read the installed package's supported interface rather than relying on a remembered export option. Fixed-effects and clustering syntax and defaults vary across estimators.
- `haven::read_dta()` can retain labelled numeric values. Choose explicit labels or factor conversion only when it matches the variable definition.
- In staggered-DiD code, verify the selected estimator's cohort-year and never-treated encoding; do not assume a treatment indicator is accepted as the cohort variable.
- Inspect returned object structure before indexing numerical results; vectors, matrices, and named components differ by estimator/version.
- `here()` needs a stable project root; verify it instead of changing the working directory.
- Guard inverse-link boundaries before evaluating `qnorm()`. Use `seq_len(n)` for a possibly empty sequence, and prefer type-stable operations when return types matter.
