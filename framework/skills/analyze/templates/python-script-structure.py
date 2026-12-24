"""
[NN]_[script_name].py
Purpose: [one sentence]
Project: [Project Name]
Paper: [Author (Year)], Section [X]
Inputs: [data/cleaned/analysis_data.parquet]
Outputs: [data/cleaned/analysis_panel.dta, optional explorations/<slug>/output/objects/figure_data.csv]
"""

# --- Packages ----------------------------------------------------------------
from pathlib import Path
import numpy as np
import pandas as pd
# Estimation normally runs in the Stata stage; add Python estimators only for
# a requested cross-check or documented deviation from language-policy.md.
# import matplotlib.pyplot as plt
# import seaborn as sns
# [add project-specific packages]

# --- Paths -------------------------------------------------------------------
# All paths relative to project root. No os.chdir(), no absolute paths.
ROOT = Path(__file__).resolve().parents[2]  # Adjust depth to reach project root
# Outputs go to the exploration, never to manuscript/ (INV-18; PI promotes via /promote)
EXPL = ROOT / "explorations" / "[slug]" / "output"
TABLE_DIR = EXPL / "tables"
FIGURE_DIR = EXPL / "figures"
OBJECT_DIR = EXPL / "objects"
for d in (TABLE_DIR, FIGURE_DIR, OBJECT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# --- Seed --------------------------------------------------------------------
# Keep this seed block only when stochastic operations are used. Use this
# generator explicitly; record the seed and algorithm settings in the output.
SEED = 12345
rng = np.random.default_rng(SEED)

# --- Paper-to-Code Naming Map -----------------------------------------------
# Reference the project's shared naming map.
# Paper Symbol       | Code Name        | Description
# Y_{it}             | outcome          | [outcome variable]
# D_{it}             | treatment        | [treatment indicator]
# X_{it}             | controls         | [control vector]
# \hat{\beta}        | beta_hat         | [main coefficient]

# --- Data --------------------------------------------------------------------
df = pd.read_parquet(ROOT / "data" / "cleaned" / "analysis_data.parquet")
# Alternative: df = pd.read_csv(ROOT / "data" / "cleaned" / "analysis_data.csv")

print(f"Observations: {len(df)}")
print(f"Variables: {df.shape[1]}")

# --- Preparation or Specified Analysis ----------------------------------------
# [Validate keys, joins, missingness, sample counts, and variable construction]
# [Preserve source provenance and record consequential construction decisions]

# --- Save Reusable Artifacts --------------------------------------------------
# Choose formats for the downstream consumer; do not serialize every temporary
# variable. Save reusable cleaned data to data/cleaned and computed objects here.
# diagnostics.to_csv(OBJECT_DIR / "construction_checks.csv", index=False)
# For a Stata handoff, check names, types, dates, labels, missing codes and precision
# before and after import. Supply the project's date and label mappings as needed.
# df.to_stata(ROOT / "data" / "cleaned" / "analysis_panel.dta", write_index=False)
# Optional descriptive plot data, with column definitions and units documented:
# figure_data.to_csv(OBJECT_DIR / "figure_data.csv", index=False)

# --- Export Tables -----------------------------------------------------------
# Export bare tabular (no \begin{table} wrapper) -- INV-13
# with open(TABLE_DIR / "reg_main.tex", "w") as f:
#     f.write(tex_output)

# --- Export Figures ----------------------------------------------------------
# No titles inside matplotlib/seaborn -- INV-12. Titles go in LaTeX \caption{}
# fig.savefig(FIGURE_DIR / "fig_main.pdf", bbox_inches="tight")

print("Script complete: [NN]_[script_name].py")
