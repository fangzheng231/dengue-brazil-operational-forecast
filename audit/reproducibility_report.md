# Final Reproducibility & Provenance Audit Summary (`v1.1-submission-audited`)

- **Previous Commit Audited**: `ae59b7e`
- **Release Tag**: `v1.1-submission-audited`
- **Audit Finalized**: `2026-12-16 15:23:08`
- **Scope Boundary**: This audit independently recomputes cohort attrition directly from the 16 raw annual SINAN municipal extract files (`data_integrity_manifest.csv`) and independently recomputes all point, interval, early-warning, and paired bootstrap statistics from archived city-day predictions. Full end-to-end retraining of all models in a clean environment (`R12`) is distinguished as a separate confirmatory step and is not conflated with metric recomputation.

## 1. Independent Cohort & Raw Data Integrity Verification (C01–C14)
- Direct row-level parsing of all 16 annual SINAN Parquet extracts (`2010–2025`, SHA-256 verified in `data_integrity_manifest.csv`) independently reproduces **3,608,654** raw records (`2,188,237` in 2010–2023; `1,420,417` in 2024–2025) and **2,965,270** confirmed cases (`1,635,729` development + `1,329,541` external validation) in `cohort_flow_reproduced.csv`.
- **Deduplication Clarification**: Public DATASUS SINAN files omit patient identifiers; no demographic-key two-stage deduplication was executed in the modeling pipeline (preventing spurious deletion of distinct patients sharing demographic attributes on high-incidence days). `README.md` and `docs/CASE_DEFINITION.md` are aligned accordingly.

## 2. Headline Point Forecasts & NB-GLM Specification (A01–A17, R01–R03)
- All 10 primary WAPE benchmarks (`M0/M1/M2` in 2022–2023; `M0/M1/M2/M4/B1/NB-GLM/Refit-M2` in 2024–2025) reproduce with **0.00 pp** discrepancy (`reproducibility_comparison.csv`).
- **NB-GLM Exact Frozen Model (A16–A17)**: `pred_NBGLM_lin` is strictly isolated from `NB-GAM` (`268.36%` WAPE in 2024–2025) and matches an exact 14-parameter log-link linear specification (`max_log_err = 2.31e-14`) using `log1p(nowcast_7d_sum)`, 7-day lagged `log1p(nowcast_7d_sum)`, 2nd-order Fourier harmonics (`sin1/cos1/sin2/cos2`), and 8 city intercepts (no splines, no weather terms).
- **Estimator & Boundary Disclosure (R01–R03)**: Refitting unpenalized `statsmodels` Negative Binomial GLM (`alpha=0.2–0.5`) on 2010–2021 reproduces all 6 continuous slopes within `0.001–0.005`, with a ~`0.07` log-intercept offset attributable to original training-script estimation/initialization settings. Projecting the exact frozen 14-parameter NB-GLM onto 2022–2023 yields Micro-WAPE **22.30%** (`22.2976%`, 95% CI `19.91%–24.95%`, MAE `63.45`, Bias `+1.66`, Peak WAPE `17.35%` / `17.55%`), differing by `0.02 pp` from the `22.28%` reported in earlier tables due to boundary/rounding precision.

## 3. Early Warning Verification Under Frozen 5%-FAR Protocol (H03–H12, R04)
Evaluated across the 4 incident waves (out of 8 merged waves) in 2024–2025 using thresholds calibrated on 2022–2023 at 5%-FAR (`early_warning_reproduced.csv`):
- **M2 Point** (`Tau=0.836`): **2/4** pre-wave, median lead **+4.0 days** (`[0, -8, +8, +8]`), daily FAR `2.21%`, Sensitivity `97.01%`, Precision `91.75%`.
- **E3-NB Upper** (`Tau=1.312`): **3/4** pre-wave, median lead **+5.5 days** (`[+2, -5, +9, +11]`), daily FAR `4.63%`, Sensitivity `98.80%`, Precision `84.38%`.
- **NB-GLM Point** (`Tau=0.885`): **2/4** pre-wave, median lead **-0.5 days** (`[-4, -9, +3, +20]`), daily FAR `1.73%`, Sensitivity `96.84%`, Precision `93.40%`.
- **B1 Point** (`Tau=0.885`): **0/4** pre-wave, median lead **-6.0 days** (`[-3, -11, -9, 0]`; `1/4` and `-4.0 d` under earlier `Tau=0.831`), daily FAR `1.99%`, Sensitivity `96.50%`, Precision `92.47%`.

## 4. Configuration Provenance for B01–B11 & Early U7 Lineage (R05)
- **B01–B02 (2022–2023 Peak WAPE)**: Identical predictions evaluated on two peak masks — fixed training threshold `y_true > thr_7d` (`n=694`: M2 `23.19%`, B1 `21.08%`) vs `phase == 'peak'` (`n=691`: M2 `23.85%`, B1 `21.55%`).
- **B03–B04 & R05 (2022–2023 U7 Lineage)**: `v4_e3_u7_calibration.csv` (`92.19% / 492.31`) -> `v5_3_classical_baselines.csv` (`89.37% / 439.8`) -> `v10_visible_u7_2022_2023.csv` (`94.24% / 423.7`) -> final strict `Visible-U7` in `v11_visible_u7_2022_2023.csv` (`92.22% / 419.3`).
- **B05–B09 (2024–2025 M2 Intervals)**: Standard `U7` (`v5_5`: `89.88% / 84.79% / 3305.1 / 1909.8 / 8.77%`) vs strict 35-day `Visible-U7` (`v9`: `89.95% / 87.01% / 3058.6 / 1888.1 / 8.65%`).
- **B10 (M0 vs M2 p-value)**: Monte Carlo variation across block-bootstrap implementations for the same non-significant `-1.15 pp` difference (`0.416`, `0.390`, `0.364`).
- **B11 (Weather Features)**: All core modeling scripts consistently define **14** rolling lagged ERA5-Land weather predictors (`WEATHER_COLS`).
