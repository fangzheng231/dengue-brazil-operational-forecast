# Data Leakage Audit Report (Items J01–J17)

| ID | Audit Item | Verification Status | Code / Data Evidence & Operational Boundary |
| :--- | :--- | :---: | :--- |
| **J01** | Temporal train/test split | PASS | Development trained strictly on `2010-01-01..2021-12-31` (2022–2023 internal test) and evaluated frozen on independent `2024-01-01..2025-12-31` (`2010–2023` and `2024–2025` raw SINAN files are also period-isolated in `02_harmonize_and_deduplicate_sinan.py`). |
| **J02** | Hyperparameter selection | PASS | 2024–2025 external validation set never entered hyperparameter tuning or model selection; Panel A models are frozen at 2021-12-31. |
| **J03** | Feature scaling / standardization | PASS | Scalers and encoding parameters fitted exclusively on training folds. |
| **J04** | Lag features | PASS | All incidence lags (`inc_lag_0..28`, `rt_inc_lag_*`, `nc_inc_lag_*`) are strictly backward-looking (`<= t`); target window is `t+1..t+7`. |
| **J05** | Rolling statistics | PASS | Rolling 7/14/28-day means, SDs, and growth rates use right-aligned causal windows ending at `t`. |
| **J06** | Nowcast estimation | PASS | Gamma–Poisson Empirical-Bayes nowcasts at origin `t` use only events with `notif_date <= t` (or `digit_date <= t` for `DT_DIGITA`). |
| **J07** | Completeness curve estimation | PASS | Reporting completeness curves are estimated from historical settled windows available prior to origin `t`. |
| **J08** | Conformal calibration visibility | PASS | Strict **Visible-U7** enforces `target_end + 35 days <= forecast_origin` before adding any residual to the nonconformity pool (`v9`/`v11`), distinguishing it cleanly from earlier standard U7 (`v5_5`). |
| **J09** | NB dispersion estimation | PASS | Method-of-moments dispersion parameter uses warm-start / visible historical residuals only, never future evaluation residuals. |
| **J10** | Meteorological reanalysis latency | DISCLOSED | Main models use 14 lagged ERA5-Land rolling features (`w1_7`, `w8_14`, `w15_28`); operational ~5-day ERA5-Land release latency is explicitly acknowledged and tested via weather-ablation / latency sensitivity analyses. |
| **J11** | LOCO training isolation | PASS | Leave-One-City-Out (`E5`) excludes all labels from the held-out target city during training. |
| **J12** | Cross-city interval calibration | PASS | `E5-NB-Global` uses source-city calibration scores only; `E5-NB-Local` updates strictly on target-city visible residuals. |
| **J13** | Few-shot adaptation (`E6`) | PASS | 1-year adaptation uses only the designated adaptation window prior to evaluation dates. |
| **J14** | Outbreak thresholds | PASS | City-specific Q85 thresholds (`outbreak_threshold`) are computed strictly from historical training period (`2010–2021`), never from 2024–2025. |
| **J15** | Retrospective final classification | DISCLOSED | `CLASSI_FIN` reflects final case classification after diagnostic investigation; this retrospective registry limitation is explicitly documented in Methods & Limitations. |
| **J16** | Timestamp replay vs true snapshots | DISCLOSED | Causal as-of-`t` replay using `DT_NOTIFIC` and `DT_DIGITA` approximates but does not equate to archived weekly SINAN database snapshots (later edits/reclassifications cannot be observed). |
| **J17** | Public release lag | DISCLOSED | Public DATASUS batch release schedules are not available retrospectively and are explicitly noted as unmodeled beyond `DT_DIGITA`. |
