"""Filter confirmed SINAN dengue records (2010-2025), output data-driven cohort_flow.csv, and build the 8-city daily panel."""
from pathlib import Path
import pandas as pd

TARGET_MUNI6 = ["130260", "230440", "261160", "310620", "330455", "355030", "520870", "530010"]
CODES_2010_2023 = {"1", "2", "3", "4", "10", "11", "12"}
CODES_2014_2025 = {"10", "11", "12"}

def _filter_period(files: list[Path], yr_lo: int, yr_hi: int, codes: set[str]):
    raw = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    n_raw = len(raw)
    raw["muni6"] = raw["muni6"].astype(str).str.strip().str[:6]
    df = raw[raw["muni6"].isin(TARGET_MUNI6)].copy()
    n_city = len(df)
    cls = df["CLASSI_FIN"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    df = df[cls.isin(codes)].copy()
    n_conf = len(df)
    df["onset_date"] = pd.to_datetime(df["DT_SIN_PRI"], errors="coerce").dt.normalize()
    df["notif_date"] = pd.to_datetime(df["DT_NOTIFIC"], errors="coerce").dt.normalize()
    df["digit_date"] = pd.to_datetime(df.get("DT_DIGITA"), errors="coerce").dt.normalize()
    df = df[df["onset_date"].between(f"{yr_lo}-01-01", f"{yr_hi}-12-31")].copy()
    n_onset = len(df)
    df = df[df["notif_date"].notna() & (df["notif_date"] >= df["onset_date"])].copy()
    miss_dig = df["digit_date"].isna() | (df["digit_date"] < df["notif_date"])
    df.loc[miss_dig, "digit_date"] = df.loc[miss_dig, "notif_date"]
    df["is_lab"] = (df["CRITERIO"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True) == "1").astype("int8")
    return df[["muni6", "onset_date", "notif_date", "digit_date", "is_lab"]], (n_raw, n_city, n_conf, n_onset, len(df))

def build_cohort_and_daily_panel(
    raw_dirs: list[Path],
    out_events: Path = Path("data/interim/clean_confirmed_events_2010_2025.parquet"),
    out_daily: Path = Path("data/interim/daily_cases_8cities_2010_2025.parquet"),
    out_flow: Path = Path("results/metrics/cohort_flow.csv"),
) -> pd.DataFrame:
    by_name = {f.name: f for d in reversed(raw_dirs) if d.exists() for f in d.glob("sinan_8cities_*.parquet")}
    files = [by_name[k] for k in sorted(by_name)]
    assert len(files) == 16, f"Expected 16 annual files (2010-2025), found {len(files)}"
    f10 = [f for f in files if int(f.stem.split("_")[-1]) <= 2023]
    f24 = [f for f in files if int(f.stem.split("_")[-1]) >= 2024]
    df10, s10 = _filter_period(f10, 2010, 2023, CODES_2010_2023)
    df24, s24 = _filter_period(f24, 2024, 2025, CODES_2014_2025)
    df = pd.concat([df10, df24], ignore_index=True)
    tot = [a + b for a, b in zip(s10, s24)]

    flow = pd.DataFrame([
        {"step": "1_eight_city_raw_extract", "records": tot[0], "excluded": 0, "period_2010_2023": s10[0], "period_2024_2025": s24[0]},
        {"step": "2_target_muni6_verified", "records": tot[1], "excluded": tot[0] - tot[1], "period_2010_2023": s10[1], "period_2024_2025": s24[1]},
        {"step": "3_confirmed_classi_fin", "records": tot[2], "excluded": tot[1] - tot[2], "period_2010_2023": s10[2], "period_2024_2025": s24[2]},
        {"step": "4_valid_onset_window", "records": tot[3], "excluded": tot[2] - tot[3], "period_2010_2023": s10[3], "period_2024_2025": s24[3]},
        {"step": "5_valid_nonnegative_notif_lag", "records": tot[4], "excluded": tot[3] - tot[4], "period_2010_2023": s10[4], "period_2024_2025": s24[4]},
    ])
    out_flow.parent.mkdir(parents=True, exist_ok=True)
    flow.to_csv(out_flow, index=False)
    out_events.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_events, index=False)

    agg = df.groupby(["muni6", "onset_date"]).agg(cases=("is_lab", "size"), lab_cases=("is_lab", "sum")).reset_index().rename(columns={"onset_date": "date"})
    grid = pd.MultiIndex.from_product([TARGET_MUNI6, pd.date_range("2010-01-01", "2025-12-31", freq="D")], names=["muni6", "date"]).to_frame(index=False)
    daily = grid.merge(agg, on=["muni6", "date"], how="left")
    daily["cases"] = daily["cases"].fillna(0).astype("int32")
    daily["lab_cases"] = daily["lab_cases"].fillna(0).astype("int32")
    out_daily.parent.mkdir(parents=True, exist_ok=True)
    daily.to_parquet(out_daily, index=False)
    return flow

if __name__ == "__main__":
    print(build_cohort_and_daily_panel([Path("data/raw/sinan_2010_2025"), Path("data/raw/sinan_yearly"), Path("data/raw/sinan_ext_2024_2025")]))
