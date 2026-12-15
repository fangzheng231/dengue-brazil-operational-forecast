# Reporting Delays and Dengue Forecasting in Brazil

Analytical code, configurations, summary metrics, and reproducibility documentation for:

> **Impact of reporting delays on short-term dengue forecasting and outbreak early warning in eight Brazilian cities**

## Key Study Parameters
- **Cohort**: `2,965,270` confirmed cases across 8 Brazilian cities (`2010–2025`; `46,416` evaluated city-days)
- **Splits**: Development/CV (`2010–2021`), Locked Holdout (`2022–2023`, `n = 5,784`), Independent Temporal Validation (`2024–2025`, `n = 5,792`)
- **Models**: `M0–M4` (XGBoost), `B1` (Nowcast Persistence), `NB-GLM`, `NB-GAM`, `E5/E6` (LOCO-CV)
- **Calibration & Warning**: `Visible-U7` (7d horizon, 35d embargo, 90d window, `clip = 2.0`), frozen `5%-FAR` thresholds

## Verification
```bash
python tests/test_reproducibility_consistency.py
```
