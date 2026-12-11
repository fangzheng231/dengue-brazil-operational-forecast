# Short-Term Dengue Forecasting Under Real-World Surveillance Constraints

Reproducible analysis and visualization code for the manuscript:

> **Short-Term Dengue Forecasting Under Real-World Surveillance Constraints: Reporting-Delay Awareness, Cross-City Generalization, and Uncertainty Calibration**

## Overview

Core evaluation, statistical inference, and figure-generation scripts (8 Brazilian municipalities, 2010–2023; 1,635,729 confirmed dengue cases; 2022–2023 temporal holdout):

- `scripts/v4_1_fix_rt_baselines.py`: Pseudo-prospective reporting-delay tracks (M0–M4) vs. raw and nowcast-adjusted 7-day persistence baselines with 14-day block bootstrap tests.
- `scripts/v4_1_audit_and_baselines.py`: Real-time LOCO-CV calibration controls (`E5-Pois`, `E5-NB-Global`, `E5-NB-Local`, `E6-NB`) and reporting-delay × spatial-transfer interaction test.
- `scripts/v4_2_b1_and_paired_cis.py`: Conformal calibration and outbreak early-warning comparison (`B1-U3/U7` vs. `E3/E3-NB`) and paired 95% block bootstrap confidence intervals.
- `scripts/v4_2_replot_figs_4_5_6.py`: Generates publication figures (Figures 4, 5, and 6).
- `scripts/v4_1_plot_early_warning_waves.py`: Generates wave-by-wave outbreak early-warning figure (Figure 7).

## Data Sources

All primary datasets are publicly available and are not redistributed in this repository:
1. **Dengue surveillance**: Brazil Ministry of Health — DATASUS / SINAN (2010–2023).
2. **Meteorology**: Copernicus Climate Data Store — ERA5-Land (0.1°) and ERA5 (0.25°).
3. **Population denominators**: Brazilian Institute of Geography and Statistics (IBGE).

Place preprocessed parquet files (`features_v2_nowcast.parquet`, `v2_m0_m4_predictions.parquet`, `v4_e5_e6_realtime_loco_predictions.parquet`) under `data/processed/` before running the scripts.

## Quick Start

    pip install -r requirements.txt
    python scripts/v4_1_fix_rt_baselines.py
    python scripts/v4_1_audit_and_baselines.py
    python scripts/v4_2_b1_and_paired_cis.py
    python scripts/v4_2_replot_figs_4_5_6.py
    python scripts/v4_1_plot_early_warning_waves.py

## License

Released under the MIT License.

