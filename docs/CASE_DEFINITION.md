# SINAN Cohort Attrition & Case Definition Audit (Table S29)

Generated directly by `scripts/02_harmonize_and_deduplicate_sinan.py` (`results/metrics/cohort_flow.csv`):
- **Development period (2010–2023 annual files)**: `CLASSI_FIN` in `{"1","2","3","4","10","11","12"}` (retaining legacy SINAN-Online transition codes `1–4` alongside `10–12`; excluding `8` *inconclusivo*), `DT_SIN_PRI` in `2010-01-01..2023-12-31`, and `DT_NOTIFIC >= DT_SIN_PRI` -> **`1,635,729`** cases.
- **External validation period (2024–2025 annual files)**: `CLASSI_FIN` in `{"10","11","12"}`, `DT_SIN_PRI` in `2024-01-01..2025-12-31`, and `DT_NOTIFIC >= DT_SIN_PRI` -> **`1,329,541`** cases.
- **Combined cohort & daily series verification**: **`2,965,270`** cases across **`46,752`** city-days (`8 cities × 5,844 days`), with **0 city-day discrepancies** against the modeling panel (`master_panel_8cities_2010_2025.parquet`).
- **No demographic-key deduplication**: Public DATASUS SINAN files omit patient identifiers; demographic-key deduplication is intentionally omitted to avoid discarding distinct patients during surge days.
