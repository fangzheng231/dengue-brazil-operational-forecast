import time
from pathlib import Path
import pandas as pd
import pysus

TARGET_CITIES_6 = {
    "330455", "355030", "310620", "530010",
    "520870", "230440", "261160", "130260",
}

KEEP_COLS = [
    "DT_SIN_PRI", "DT_NOTIFIC", "DT_DIGITA",
    "CLASSI_FIN", "CRITERIO",
    "SG_UF_NOT", "ID_MUNICIP", "ID_MN_RESI",
    "CS_SEXO", "NU_IDADE_N", "EVOLUCAO",
]

out_dir = Path("data/raw/sinan_yearly")
out_dir.mkdir(parents=True, exist_ok=True)

# 如果之前已下过 2019，直接复用
old_2019 = Path("data/raw/sinan_8cities_2019.parquet")
new_2019 = out_dir / "sinan_8cities_2019.parquet"
if old_2019.exists() and not new_2019.exists():
    old_2019.replace(new_2019)

years = list(range(2010, 2024))
summary_rows = []

for y in years:
    out_file = out_dir / f"sinan_8cities_{y}.parquet"
    if out_file.exists():
        print(f"[{y}] 已存在，跳过下载。")
        sub = pd.read_parquet(out_file)
    else:
        sub = None
        for attempt in range(1, 4):
            try:
                print(f"[{y}] 正在下载 (第 {attempt} 次尝试)...")
                df = pysus.ftp.sinan(disease="deng", year=y, as_dataframe=True)
                cols = [c for c in KEEP_COLS if c in df.columns]
                sub = df[cols].copy()
                sub["muni6"] = (
                    sub["ID_MN_RESI"].astype(str).str.strip()
                    .str.replace(r"\.0$", "", regex=True).str[:6]
                )
                sub = sub[sub["muni6"].isin(TARGET_CITIES_6)].copy()
                sub["file_year"] = y
                del df
                sub.to_parquet(out_file, index=False)
                print(f"[{y}] 完成，过滤后 {len(sub):,} 条。")
                break
            except Exception as e:
                print(f"[{y}] 下载异常: {e}")
                time.sleep(5)
        if sub is None:
            print(f"[{y}] 连续失败，请稍后重跑脚本续传。")
            continue

    vc = sub["CLASSI_FIN"].astype(str).str.strip().value_counts(dropna=False).to_dict()
    vc["year"] = y
    vc["total"] = len(sub)
    summary_rows.append(vc)

summary_df = pd.DataFrame(summary_rows).set_index("year").fillna(0).astype(int)
print("\n=== 2010–2023 逐年 CLASSI_FIN 分布核查表 ===")
print(summary_df.to_string())
summary_df.to_csv("data/raw/sinan_yearly_classi_fin_summary.csv")
