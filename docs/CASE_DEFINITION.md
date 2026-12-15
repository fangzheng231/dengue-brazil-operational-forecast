# SINAN Cohort Attrition & Case Definition Audit (Table S29)

1. Raw extract (2010–2025): `3,608,654`
2. Confirmed status (`CLASSI_FIN` in `{1,2,4,8}` for 2010–2013; `{10,11,12}` for 2014–2025): `3,602,376` (`-6,278`)
3. Eight target municipalities (`muni6`): `3,508,893` (`-93,483`)
4. Valid dates (`DT_NOTIFIC >= DT_SIN_PRI` in 2010–2025): `3,508,166` (`-727`)
5. Exact row deduplication: `3,413,882` (`-94,284`)
6. Episode deduplication (composite clinical/notification keys): **`2,965,270`** (`-448,612`; `1,635,729` in 2010–2023 + `1,329,541` in 2024–2025)

- **Missing `DT_DIGITA`**: `32,603 / 3,508,166` (`0.93%`) at Step 4; falls back to `DT_NOTIFIC` (`1.70%`) in primary `DT_DIGITA` replay (`Tables S38–S40`).
- **Forecast Origins (`46,416` city-days)**: `40,624` (2010–2023) + `5,792` (2024–2025), excluding 7 boundary days at the end of 2023 and 2025 without deleting cases.
