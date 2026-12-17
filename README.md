## Final Submission Sync (`v1.2-submission-final`)
- **Analytical Freeze**: Predictions and core metrics are unchanged from `v1.1-submission-audited` (`7ce7729caf5ba57b678dae40e2779c3961f113e7`).
- **Final Cohort**: 8 Brazilian municipalities (2010–2025), 2,965,270 confirmed records (46,752 city-days; 14 ERA5/ERA5-Land features).
- **Submission Figures**: `results/figures/Figure_1.png`–`Figure_4.png` and `Figure_S1.png`–`Figure_S8.png` match the final manuscript/appendix byte-for-byte (see `docs/VERSION_ALIGNMENT_MAP.md`).
- **Independent Audit**: `audit/` adds `INDEPENDENT_VERIFICATION_REPORT.md`, `HUB_VERSION_ALIGNMENT_REPORT.md`, and 81 CSVs in `audit/figure_arrays/`.
- **Quick Check**: `pytest tests/test_reproducibility_consistency.py`

---
# Reporting Delays and Dengue Forecasting in Brazil

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/badge/Release-v1.0--submission-green.svg)](https://github.com/fangzheng231/dengue-brazil-operational-forecast/releases)

Analytical code, configurations, city-day predictions, summary metrics, and reproducibility audits for:
> **Impact of reporting delays on short-term dengue forecasting and outbreak early warning in eight Brazilian cities**

## 1. Environment & Installation (Python 3.10+)
```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. End-to-End Execution Order
1. **SINAN Acquisition, Harmonization & Confirmed-Case Filtering (2010-2025, no demographic-key deduplication; see `docs/CASE_DEFINITION.md`)**: `scripts/01_download_sinan_2010_2025.py` -> `scripts/02_harmonize_and_deduplicate_sinan.py` (`results/metrics/cohort_flow.csv`, `n = 2,965,270` cases; individual microdata excluded per `data/README.md`).
2. **Population, ERA5 Weather (`~/.cdsapirc`) & Features**: `scripts/step5_fetch_population.py`, `scripts/step6_fetch_weather_and_merge.py`, `scripts/step6b_fetch_precip_era5.py`, `scripts/step7_build_features_and_phases.py`.
3. **Forecasting & Spatial Transfer**: `scripts/step8_main_modeling.py`, `scripts/step1_nowcasting_m0_m4.py`, `scripts/step6_e5_e6_realtime_loco.py`.
4. **2024-2025 External Validation Panel**: `scripts/04_build_2024_2025_external_features.py` -> `results/predictions/predictions_2024_2025_notification.csv` (`n = 5,792` city-days) & `predictions_2024_2025_digitization.csv`.
5. **Conformal Calibration & Outbreak Early Warning**: `scripts/step1_e3_u7_early_warning.py`, `scripts/03_merge_outbreak_waves.py` (merges inter-wave gaps `< 7` days to produce the primary 8-wave 2024-2025 table; unmerged 9-wave sensitivity is archived in `results/sensitivity/`).
6. **Reproducibility & Provenance Audit (`audit/`)**: Complete 14-file audit bundle (16 raw-file SHA-256 manifests, independent cohort & metric recomputations, NB-GLM closed-form verification, frozen 5%-FAR early-warning audit, and data-leakage audit `J01-J17`).
7. **Table/Figure Mapping**: See `docs/TABLE_FIGURE_MAPPING.csv` for exact mapping to Tables 1-5, Figures 1-7, and Supplementary Tables S1-S40 (`S34` = TRIPOD+AI; `S35-S40` = `DT_DIGITA` audits).

## 3. Automated Data-Driven Verification
```bash
python tests/test_reproducibility_consistency.py
```

