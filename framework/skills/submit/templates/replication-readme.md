# Data and code availability

[Describe the replication scope, target requirements and license. Replace examples with the actual handoffs and omit unused languages.]

## Data availability

| Source and version | Access and restrictions | Location or identifier | Acquisition instructions and dictionary |
|---|---|---|---|
| [source] | [terms] | [URL or path] | [steps and citation] |

## Computational requirements

- [Tested OS, hardware, memory, runtime and date]
- [Python environment, Stata version and ado packages, and R or Julia environment for any supplements]
- [Installation commands, licenses and other prerequisites]

## Program order

| Example program | Input | Output | Purpose |
|---|---|---|---|
| `scripts/python/01_clean.py` | Registered inputs | `data/cleaned/analysis_panel.dta` and optional `explorations/<slug>/output/objects/figure_data.csv` | Prepare the sample and descriptive figure data |
| `scripts/stata/02_estimate.do` | `data/cleaned/analysis_panel.dta` | Tables, fitted estimates and logs under `explorations/<slug>/output/` | Check the handoff and estimate models in Stata |
| `scripts/R/03_figures.R` (optional) | `explorations/<slug>/output/objects/figure_data.csv` | `explorations/<slug>/output/figures/` | Draw a supplemental descriptive figure |

## Replication instructions

1. [Set up the environment and permitted inputs in a clean working copy. Identify unavailable or restricted steps.]
2. [Give the exact master command, working directory, runtime settings and seeds. Explain cross-language transfers and where logs and outputs appear.]
3. [Describe comparison criteria fixed before the run. Check sample membership and counts, numerical tolerances, inference and figure data. Report discrepancies and unrun checks.]

## Paper results

| Table, figure or claim | Producer | Regenerated output | Approved reference and comparison |
|---|---|---|---|
| [ID] | [program and step] | [path] | [reference, criterion and status] |

Verify the approved manuscript files and producing scripts against their recorded SHA-256 values in the configured `PROMOTIONS.md` where applicable. Compare independently regenerated results under the specified criteria. Byte equality for reruns applies only when explicitly required.
