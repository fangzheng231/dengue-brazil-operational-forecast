# Protocol Definitions & Table/Figure Mapping

## Calibration Protocols
- **Visible-U7 (Primary)**: Reconstructs historical targets `y_j^(t)` as of origin `t` over `j in [t-124, t-35]` (90d window, 35d embargo, NB-MoM `phi` clipped at `2.0`).
- **Finalized-U7**: Uses finalized 35-day matured labels as an idealized benchmark.
- **Strict OOS Warm-Start Visible-U7 (Table S9)**: Refits warm-start buffer models strictly on origins `<= 2021-06-23`.

## Manuscript & Supplementary Mapping
- **Main Tables 1–5 & Figures 1–7**: Cohort baseline, 2022–2023 real-time accuracy (`M0–M4, B1, NB-GLM, NB-GAM`), LOCO-CV (`E5/E6`), conformal intervals, early warning, TreeSHAP shift (`4.04% -> 7.07%`), and 2024–2025 validation.
- **Supplementary Tables S1–S40 & Figures S1–S5**: CV splits (`S1`), thresholds/replay (`S2–S3`), transferable features (`S4`), embargo/window (`S5–S6`), threshold/weather ablation (`S7–S8`), OOS warm-start (`S9`), 2024–2025 wave breakdown (`S10`), bootstrap/Holm (`S11–S13`), baselines/stress tests (`S14–S16`), LOCO/calibration/FAR (`S17–S24`), 2024–2025 validation & ERA5 lag (`S25–S28`), cohort flow/maturation/confusion matrices (`S29–S32`), lab-only & TRIPOD+AI (`S33–S34`), and `DT_DIGITA` entry-delay audits (`S35–S40`).
