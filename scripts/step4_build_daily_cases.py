from pathlib import Path
import pandas as pd

TARGET_CITIES_6 = [
    "130260",  # Manaus
    "230440",  # Fortaleza
    "261160",  # Recife
    "310620",  # Belo Horizonte
    "330455",  # Rio de Janeiro
    "355030",  # Sao Paulo
    "520870",  # Goiania
    "530010",  # Brasilia
]

CONFIRMED_CODES = {"1", "2", "3", "4", "10", "11", "12"}

in_dir = Path("data/raw/sinan_yearly")
files = sorted(in_dir.glob("sinan_8cities_*.parquet"))
assert len(files) == 14, f"预期 14 个年度文件，实际找到 {len(files)} 个"

dfs = [pd.read_parquet(f) for f in files]
raw = pd.concat(dfs, ignore_index=True)
n_raw = len(raw)

# 1. 清洗确诊编码与日期
raw["classi_clean"] = raw["CLASSI_FIN"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
raw["criterio_clean"] = raw["CRITERIO"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)

conf = raw[raw["classi_clean"].isin(CONFIRMED_CODES)].copy()
n_conf = len(conf)

conf["onset_date"] = pd.to_datetime(conf["DT_SIN_PRI"], errors="coerce").dt.normalize()
conf["notif_date"] = pd.to_datetime(conf["DT_NOTIFIC"], errors="coerce").dt.normalize()

# 2. 筛选有效发病日期（严格落在 2010-01-01 至 2023-12-31）
valid_date_mask = (
    conf["onset_date"].notna()
    & (conf["onset_date"] >= "2010-01-01")
    & (conf["onset_date"] <= "2023-12-31")
)
conf = conf[valid_date_mask].copy()
n_valid_date = len(conf)

# 3. 检查并记录报迟异常（负延迟或缺失报告日）
conf["lag_days"] = (conf["notif_date"] - conf["onset_date"]).dt.days
n_notif_na = int(conf["notif_date"].isna().sum())
n_neg_lag = int((conf["lag_days"] < 0).sum())

# 剔除明显逻辑错误的负延迟记录，确保主队列与右截断队列一致
conf = conf[conf["notif_date"].notna() & (conf["lag_days"] >= 0)].copy()
n_final = len(conf)

conf["is_lab"] = (conf["criterio_clean"] == "1").astype("int8")

print("=== 1. TRIPOD+AI 数据清洗流转统计 ===")
print(f"原始 8 城记录总数      : {n_raw:,}")
print(f"确诊病例 (1-4, 10-12)  : {n_conf:,} (剔除未定论/无效: {n_raw - n_conf:,})")
print(f"发病日期在 2010-2023   : {n_valid_date:,} (剔除跨期/缺失: {n_conf - n_valid_date:,})")
print(f"报告日期缺失 / 负延迟  : 缺失 {n_notif_na:,} / 负延迟 {n_neg_lag:,}")
print(f"最终纳入个案总数       : {n_final:,}")
print(f"其中实验室确诊占比     : {conf['is_lab'].mean():.2%}")

print("\n=== 2. 报迟天数整体分位数（2010–2023）===")
print(conf["lag_days"].quantile([0, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]).round(1))

# 4. 保存精简个案表（供双轨右截断报迟实验使用）
out_dir = Path("data/interim")
out_dir.mkdir(parents=True, exist_ok=True)
events_out = out_dir / "clean_confirmed_events_2010_2023.parquet"
conf[["muni6", "onset_date", "notif_date", "is_lab"]].to_parquet(events_out, index=False)

# 5. 构建完整“8城 × 每日”日度面板并补零
agg = (
    conf.groupby(["muni6", "onset_date"])
    .agg(cases=("is_lab", "size"), lab_cases=("is_lab", "sum"))
    .reset_index()
    .rename(columns={"onset_date": "date"})
)

full_dates = pd.date_range("2010-01-01", "2023-12-31", freq="D")
grid = pd.MultiIndex.from_product(
    [TARGET_CITIES_6, full_dates], names=["muni6", "date"]
).to_frame(index=False)

daily = grid.merge(agg, on=["muni6", "date"], how="left")
daily["cases"] = daily["cases"].fillna(0).astype("int32")
daily["lab_cases"] = daily["lab_cases"].fillna(0).astype("int32")

daily_out = out_dir / "daily_cases_8cities_2010_2023.parquet"
daily.to_parquet(daily_out, index=False)

# 6. 打印 8 城 × 14 年确诊病例矩阵，检查连续性
daily["year"] = daily["date"].dt.year
pivot = daily.pivot_table(index="year", columns="muni6", values="cases", aggfunc="sum")
print("\n=== 3. 8 城 × 14 年确诊病例数矩阵 ===")
print(pivot.to_string())
print(f"\n完成！日度面板行数: {len(daily):,}，已保存至 {daily_out}")
