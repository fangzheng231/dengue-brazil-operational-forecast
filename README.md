# Effects of notification and database-entry delays on dengue forecasting and outbreak early warning in Brazil: a retrospective modelling study

[![Release](https://img.shields.io/badge/Release-v1.2.1--submission--docs-blue.svg)](https://github.com/fangzheng231/dengue-brazil-operational-forecast/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Public code, study configurations, aggregated city-day predictions, summary metrics, figure-source arrays, and independent verification reports for the manuscript prepared for submission to *The Lancet Digital Health*.

## Release & Analytical Freeze
- **Documentation & Submission Alignment (`v1.2.1-submission-docs`)**: Aligns `README.md`, `CITATION.cff`, figure numbering, provenance mapping, and independent verification artifacts with the final manuscript.
- **Analytical Freeze (`v1.1-submission-audited`, commit `7ce7729caf5ba57b678dae40e2779c3961f113e7`)**: All model predictions (`results/predictions/`), core summary metrics (`results/metrics/`), analytical scripts (`scripts/`), and 14 core audit files remain byte-identical to `v1.1-submission-audited`.
- **Original Environment (`v1.0-submission`, commit `08d9cf1`)**: Preserved in Git history.

## Study Scope & Cohort
- **Setting**: Eight major Brazilian municipalities (`2010–2025`, `46,752` city-days; 14 ERA5/ERA5-Land meteorological features).
- **Cohort Flow**: `3,608,654` raw SINAN records across 16 annual extracts → **`2,965,270` confirmed dengue records** (`1,635,729` development `2010–2023`; `1,329,541` temporal validation `2024–2025`; see `results/metrics/cohort_flow.csv`).
- **Manuscript Deliverables**: **Table 1**, **Figures 1–4**, **Supplementary Tables S1–S44**, and **Supplementary Figures S1–S8**.

## Repository Structure
- `scripts/`: Data harmonisation, delay-aware forecasting (`M0–M4`, `B1`, `NB-GLM`), Visible-U7 conformal calibration, outbreak early warning, and figure scripts.
- `results/figures/`: Byte-exact copies of **`Figure_1.png`–`Figure_4.png`** and **`Figure_S1.png`–`Figure_S8.png`** matching the submitted manuscript and appendix.
- `results/metrics/` & `results/predictions/`: Frozen municipal summary metrics and aggregated city-day predictions (`2022–2023` development holdout and `2024–2025` temporal validation).
- `docs/`: `TABLE_FIGURE_MAPPING.csv`, `VERSION_ALIGNMENT_MAP.md`, and final manuscript provenance/protocol mappings.
- `audit/`: 14 core provenance and leakage audit files (including 16-file SINAN SHA-256 checksums in `audit/data_integrity_manifest.csv`), `INDEPENDENT_VERIFICATION_REPORT.md` (12/12 PASS), `HUB_VERSION_ALIGNMENT_REPORT.md` (6/6 PASS), and 81 CSVs in `audit/figure_arrays/`.

## Quick Reproducibility Check
Verify archived metrics, Visible-U7 intervals/Winkler scores, `DT_DIGITA` audit, script mapping, and Git privacy checks without downloading raw DATASUS extracts:

    python tests/test_reproducibility_consistency.py

## Data Availability
Individual-level surveillance records are not redistributed in this repository. Publicly available annual SINAN dengue extracts can be obtained directly from DATASUS via PySUS and verified against `audit/data_integrity_manifest.csv`. ERA5/ERA5-Land meteorological data are obtainable from the Copernicus Climate Data Store.