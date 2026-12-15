# SINAN Cohort Attrition & Case Definition (Table S29)

Generated directly by `scripts/02_harmonize_and_deduplicate_sinan.py` (`results/metrics/cohort_flow.csv`):
- Development cohort (2010–2023 files, `CLASSI_FIN` in `{1,2,3,4,10,11,12}`, `DT_SIN_PRI` in `2010..2023`, `DT_NOTIFIC >= DT_SIN_PRI`): **`1,635,729`** confirmed cases.
- External validation cohort (2024–2025 files, `CLASSI_FIN` in `{10,11,12}`, `DT_SIN_PRI` in `2024..2025`, `DT_NOTIFIC >= DT_SIN_PRI`): **`1,329,541`** confirmed cases.
- Combined 16-year cohort: **`2,965,270`** confirmed cases across **`46,752`** city-days (`data/interim/daily_cases_8cities_2010_2025.parquet`).
- No demographic-key deduplication is applied because public DATASUS files omit patient IDs and demographic collisions during surges would falsely discard distinct patients.
