# Final Reproducibility & Provenance Audit Summary

- **Baseline Code Commit**: `08d9cf1` (archive bundled under release tag `v1.0-submission`)
- **Audit Finalized**: `2026-12-16 14:52:20`

## 1. Cohort & Raw Data Integrity (C01–C14)
- All 16 annual SINAN municipal extract files (`2010–2025`, SHA-256 recorded in `data_integrity_manifest.csv`) total **3,608,654** raw records (`2,188,237` in 2010–2023; `1,420,417` in 2024–2025).
- Confirmed-case classification (`CLASSI_FIN`) and valid onset/non-negative reporting-lag filtering yield **2,965,270** cases (`1,635,729` in 2010–2023; `1,329,541` in 2024–2025) with **0 city-day discrepancies** across all 46,752 city-days against the modeling panel (`cohort_flow_reproduced.csv`).

## 2. Headline Point Forecasts & NB-GLM Specification (A01–A17, E01–F07)
- All 10 primary WAPE benchmarks (`M0/M1/M2` in 2022–2023; `M0/M1/M2/M4/B1/NB-GLM/Refit-M2` in 2024–2025) reproduce with **0.00 pp** error from archived daily predictions (`reproducibility_comparison.csv`).
- **Exact NB-GLM Formula Recovery (A16–A17)**: `pred_NBGLM_lin` is strictly separated from `NB-GAM` (`268.36%` WAPE in 2024–2025) and follows an exact 14-parameter log-link linear specification (`max_log_err = 2.31e-14`) comprising `log1p(nowcast_7d_sum)`, 7-day lagged `log1p(nowcast_7d_sum)`, 2nd-order seasonal Fourier harmonics (`sin1/cos1/sin2/cos2`), and 8 city intercepts (no weather terms, no splines).
- **2022–2023 NB-GLM Complete Metrics**: Micro-WAPE **22.30%** (95% CI `19.91%–24.95%`, vs `22.28%` reported, `0.02 pp` rounding difference), Macro-WAPE **27.20%**, MAE **63.45**, Bias (`pred - obs`) **+1.66**, Peak WAPE **17.35%** (`y_true > thr_7d`, `n=694`) / **17.55%** (`phase == 'peak'`, `n=691`), Visible-U7 **91.34% / 95.24%** coverage, width **348.6**, Winkler-95 **446.6** (`nb_glm_full_metrics.csv`).
- **2024–2025 NB-GLM Complete Metrics**: Micro-WAPE **24.23%** (95% CI `21.90%–26.64%`), Macro-WAPE **30.05%**, MAE **387.42**, Bias **-165.15**, Peak WAPE **24.09%** (`n=1,170`), paired vs M2 **-3.01 pp** (`p_raw=0.058`, `p_holm=0.29`), Visible-U7 **90.38% / 91.88%** coverage, width **2,936.8**, Winkler-95 **3,525.9**; native `DT_DIGITA` Micro-WAPE **61.62%**.

## 3. Resolution of Reported Numerical Differences (B01–B11)
- **B01–B02 (2022–2023 Peak WAPE)**: Identical model predictions evaluated on two peak masks — `y_true > thr_7d` (`n=694`: M2 `23.19%`, B1 `21.08%`) vs `phase == 'peak'` (`n=691`: M2 `23.85%`, B1 `21.55%`).
- **B03–B04 (2022–2023 M2 Intervals)**: `92.22% / 419.3` corresponds to strict `Visible-U7` (`v11_visible_u7_2022_2023.csv`); earlier `88.62% / 442.3` reflects prior non-strict U7 configuration.
- **B05–B09 (2024–2025 M2 Intervals)**: `89.88% / 84.79% / 3305.1 / 1909.8 / 8.77%` is standard `U7` (`v5_5_ext_val_intervals_2024_2025.csv`); `89.95% / 87.01% / 3058.6 / 1888.1 / 8.65%` is strict 35-day `Visible-U7` (`v9_visible_u7_2024_2025.csv`).
- **B10 (2024–2025 M0 vs M2 p-value)**: Both `0.416` and `0.390` (and `0.364` under `seed=42`) reflect Monte Carlo sampling variation across block-bootstrap implementations for the same non-significant `-1.15 pp` difference.
- **B11 (Weather Predictors)**: All core modeling scripts use **14** rolling lagged ERA5-Land weather features (`WEATHER_COLS`: 6 short-window + 5 mid-window + 3 long-window).

## 4. Audit Bundle
All 14 audit files in `audit/` passed privacy, schema, and SHA-256 integrity checks (`reproduction_log.txt`).
