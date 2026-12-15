from pathlib import Path
MUNI6 = {"130260","230440","261160","310620","330455","355030","520870","530010"}
def run(out=Path("data/raw/sinan_2010_2025")):
    from pysus.online_data.SINAN import download
    out.mkdir(parents=True, exist_ok=True)
    miss = []
    for yr in range(2010, 2026):
        df = download(disease="DENG", year=yr)
        if df is None or len(df) == 0:
            miss.append(yr); continue
        df["muni6"] = df["ID_MN_RESI"].astype(str).str.strip().str[:6]
        sub = df[df["muni6"].isin(MUNI6)].copy()
        sub["file_year"] = yr
        sub.to_parquet(out / f"sinan_8cities_{yr}.parquet", index=False)
    if miss: raise RuntimeError(f"Missing years: {miss}")
if __name__ == "__main__": run()
