# Data and Code Availability Statement

## Overview

[Brief description of the replication package]

## Data Availability

| Data Source | Access | Location | Notes |
|-------------|--------|----------|-------|
| [Source] | [Public/Restricted] | [URL/path] | [How to obtain] |

## Computational Requirements

- **Software:** R [version] / Python [version]
- **Packages:** [list with versions]
- **Hardware:** [approximate runtime, memory requirements]
- **OS:** [tested on]

## Description of Programs

| Script | Input | Output | Description |
|--------|-------|--------|-------------|
| `01_clean.R` | `data/raw/` | `data/cleaned/` | Data cleaning |
| `02_analysis.R` | `data/cleaned/` | `explorations/<slug>/output/tables/` | Main analysis |

## Instructions for Replication

1. Install required packages: `[command]`
2. Place raw data in `data/raw/` (see Data Availability above)
3. Run scripts in numerical order: `[command]`
4. Output appears in `explorations/<slug>/output/tables/` and `.../figures/`; the manuscript's copies in `manuscript/tables|figures/` are listed with SHA-256 in `manuscript/PROMOTIONS.md` — regenerated files should match those hashes

## References

[If using others' data, cite it here]
