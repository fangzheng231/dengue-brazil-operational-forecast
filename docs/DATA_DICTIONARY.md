# Data Dictionary

- `muni6`: 6-digit IBGE municipality code (`130260`, `230440`, `261160`, `310620`, `330455`, `355030`, `520870`, `530010`)
- `DT_SIN_PRI`: Symptom-onset date (`YYYY-MM-DD`, primary index date)
- `DT_NOTIFIC`: Clinical notification date (`YYYY-MM-DD`)
- `DT_DIGITA`: Administrative database-entry date (`YYYY-MM-DD`)
- `CLASSI_FIN`: Confirmed dengue classification (`{1,2,4,8}` in 2010–2013; `{10,11,12}` in 2014–2025)
- `CRITERIO`: Confirmation criterion (`1` = laboratory confirmed)
- `tmean`, `tmin`, `tmax`, `dtr`, `precip_sum`, `humidity`: ERA5-Land / ERA5 meteorological predictors
- `MAE`, `Micro_WAPE`, `Macro_WAPE`, `Peak_WAPE`, `All_Cov`, `Peak_Cov`, `Winkler_95`, `Sensitivity`, `FAR`, `Median_Lead`: Evaluation metrics in `results/metrics/*.csv`
