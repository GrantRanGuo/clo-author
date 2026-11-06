# ==============================================================================
# [NN]_[script_name].R
# [Purpose: one sentence]
# Project: [Project Name]
# Paper: [Author (Year)], Section [X]
# Inputs: [data/cleaned/analysis_sample.rds]
# Outputs: [explorations/<slug>/output/tables/reg_main.tex, .../figures/event_study.pdf]
# ==============================================================================

# --- Packages ----------------------------------------------------------------
library(here)
library(data.table)
library(fixest)
library(modelsummary)
library(ggplot2)
# [add project-specific packages]

# --- Seed --------------------------------------------------------------------
# Keep this seed block only when stochastic operations are used. Record the
# seed and algorithm settings; equal seeds do not match draws across languages.
set.seed(12345L)

# --- Paths -------------------------------------------------------------------
# All paths relative via here(). No setwd(), no absolute paths.
# Outputs go to the exploration, never to manuscript/ (INV-18; PI promotes via /promote)
EXPL <- here("explorations", "[slug]", "output")
dir.create(file.path(EXPL, "tables"),  recursive = TRUE, showWarnings = FALSE)
dir.create(file.path(EXPL, "figures"), recursive = TRUE, showWarnings = FALSE)
dir.create(file.path(EXPL, "objects"), recursive = TRUE, showWarnings = FALSE)

# --- Paper-to-Code Naming Map -----------------------------------------------
# (Include in 01_setup.R; reference here for quick lookup)
# Paper Symbol       | Code Name        | Description
# $Y_{it}$           | outcome          | [outcome variable]
# $D_{it}$           | treatment        | [treatment indicator]
# $X_{it}$           | controls         | [control vector]
# $\hat{\beta}$      | beta_hat         | [main coefficient]

# --- Data --------------------------------------------------------------------
df <- readRDS(here("data", "cleaned", "analysis_data.rds"))

# Document dimensions
message("Observations: ", nrow(df))
message("Variables: ", ncol(df))

# --- Analysis ----------------------------------------------------------------
# [Main analysis code here]
# Estimation normally runs in Stata; R estimation needs a documented deviation
# or an explicit cross-language comparison. Keep only packages used by this task.
# Use the installed table export interface and inspect the resulting fragment.
# Use ggplot2 for figures

# --- Save Intermediate Objects -----------------------------------------------
# Save objects needed for reproduction or handoff, not every temporary variable.
# saveRDS(model_fit, file.path(EXPL, "objects", "model_fit.rds"))
# saveRDS(main_results, file.path(EXPL, "objects", "main_results.rds"))

# --- Export Tables -----------------------------------------------------------
# Export bare tabular (no \begin{table} wrapper) -- INV-13
# writeLines(tex_output, file.path(EXPL, "tables", "reg_main.tex"))

# --- Export Figures ----------------------------------------------------------
# No titles inside ggplot -- INV-12. Titles go in LaTeX \caption{}
# ggsave(file.path(EXPL, "figures", "fig_main.pdf"), width = 6, height = 4)

message("Script complete: [NN]_[script_name].R")
