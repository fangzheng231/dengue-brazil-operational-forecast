from pathlib import Path
import pandas as pd
MUNI6 = {"130260","230440","261160","310620","330455","355030","520870","530010"}
def run(raw_dir=Path("data/raw/sinan_2010_2025")):
    files = sorted(raw_dir.glob("sinan_8cities_*.parquet"))
    assert len(files) == 16, f"Expected 16 years, got {len(files)}"
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    cls = df["CLASSI_FIN"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    yr = pd.to_numeric(df["file_year"], errors="coerce")
    df = df[((yr <= 2013) & cls.isin({"1","2","4","8"})) | ((yr >= 2014) & cls.isin({"10","11","12"}))].copy()
    df["muni6"] = df["ID_MN_RESI"].astype(str).str.strip().str[:6]
    df = df[df["muni6"].isin(MUNI6)].copy()
    df["onset_date"] = pd.to_datetime(df["DT_SIN_PRI"], errors="coerce")
    df["notif_date"] = pd.to_datetime(df["DT_NOTIFIC"], errors="coerce")
    df = df[df["onset_date"].between("2010-01-01","2025-12-31") & (df["notif_date"] >= df["onset_date"])].copy()
    df = df.drop_duplicates().sort_values(["notif_date", "CRITERIO"]).copy()
    keys = [c for c in ["muni6","onset_date","notif_date","CS_SEXO","NU_IDADE_N"] if c in df.columns]
    df = df.drop_duplicates(subset=keys, keep="first").copy()
    df.to_parquet("data/interim/clean_confirmed_events_2010_2025.parquet", index=False)
if __name__ == "__main__": run()
