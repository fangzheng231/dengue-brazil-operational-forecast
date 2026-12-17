# Final Manuscript Provenance & Evaluation Protocol Map (`v1.2.1-submission-docs`)

> **Audit Integrity Note**: Frozen files `audit/result_provenance_map.csv` and `audit/analysis_config_manifest.csv` are preserved verbatim from `v1.1-submission-audited` (`7ce7729`). This document provides the authoritative mapping to the final manuscript prepared for submission to *The Lancet Digital Health*.

## 1. Provenance Cross-Reference (`audit/result_provenance_map.csv` -> Final Manuscript)

| Provenance ID | Legacy Reference (`v1.1`) | Final Manuscript Location (`v1.2.1`) |
| :--- | :--- | :--- |
| `E01–E03` | Table 2 | **Table 1**, **Figure 2**, **Table S41** |
| `F01–F07` | Table 1 / Fig 7 | **Table 1**, **Figure 4** |
| `G08` | Table 4 / Table S9 | **Figure S8**, **Table S9** |
| `G10–G15` | Table 4 / Tables S25–S28 | **Figure 4**, **Tables S25–S28** |
| `H03–H08` | Table 5 / Table S10 | **Table 1**, **Tables S10, S32** |

## 2. Final Evaluation Protocol Definitions (Clarifying `audit/analysis_config_manifest.csv`)

| Evaluation Configuration | Authoritative Final Definition |
| :--- | :--- |
| **2022–2023 Phase Peak** | `n = 691` city-days |
| **2022–2023 Primary Outbreak Threshold** | 2010–2020 municipal **Q90** (`n = 694` city-days); historical Q85 retained as sensitivity analysis (Figure S2) |
| **2024–2025 Primary Outbreak Threshold** | 2010–2021 municipal **Q85** (`n = 1,170` city-days) |
| **Standard-U7** | Historical calibration window `origin + 35d` (secondary diagnostic; Figure 3, Figure S5) |
| **Visible-U7** | Strict operational calibration window `target_end + 35d` (primary real-time interval protocol; Figure 4, Figure S8) |