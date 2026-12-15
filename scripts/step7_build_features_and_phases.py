from pathlib import Path
import numpy as np
import pandas as pd

in_dir = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir = Path("outputs/reports")
proc_dir.mkdir(parents=True, exist_ok=True)
rep_dir.mkdir(parents=True, exist_ok=True)

panel = pd.read_parquet(in_dir / "master_panel_8cities_2010_2023.parquet")
weather_buf = pd.read_parquet(in_dir / "weather_era5land_8cities_2009_2023.parquet")
events = pd.read_parquet(in_dir / "clean_confirmed_events_2010_2023.parquet")

panel["date"] = pd.to_datetime(panel["date"]).dt.normalize()
weather_buf["date"] = pd.to_datetime(weather_buf["date"]).dt.normalize()

# =========================================================
# 1. 生成论文 Table 1：8 城流行病学、报迟与气象基线汇总
# =========================================================
events["lag_days"] = (
    pd.to_datetime(events["notif_date"]) - pd.to_datetime(events["onset_date"])
).dt.days

lag_stats = (
    events.groupby("muni6")["lag_days"]
    .agg(
        lag_median="median",
        lag_q25=lambda s: s.quantile(0.25),
        lag_q75=lambda s: s.quantile(0.75),
        lab_pct=lambda s: np.nan,  # 占位，下面用 events["is_lab"] 填
    )
    .reset_index()
)
lab_stats = events.groupby("muni6", as_index=False)["is_lab"].mean().rename(columns={"is_lab": "lab_ratio"})
lag_stats = lag_stats.drop(columns=["lab_pct"]).merge(lab_stats, on="muni6")

table1 = (
    panel.groupby(["muni6", "city"], as_index=False)
    .agg(
        pop_2022=("population", lambda s: int(s.iloc[panel.loc[s.index, "year"].eq(2022).argmax()])),
        total_cases=("cases", "sum"),
        mean_daily_inc100k=("incidence_100k", "mean"),
        max_daily_cases=("cases", "max"),
        mean_tmean=("tmean", "mean"),
        mean_humidity=("humidity", "mean"),
        annual_precip_mm=("precipitation", lambda s: s.sum() / 14.0),
    )
    .merge(lag_stats, on="muni6", how="left")
)
table1["lab_pct"] = (table1["lab_ratio"] * 100).round(1)
table1 = table1.drop(columns=["lab_ratio"])
table1.to_csv(rep_dir / "table1_baseline.csv", index=False)

print("=== 1. 论文 Table 1 基线汇总（已保存至 outputs/reports/table1_baseline.csv）===")
print(table1.round(2).to_string(index=False))

# =========================================================
# 2. 基于 2009-12~2023-12 缓冲表计算多尺度滞后气象特征（严格 <= t）
# =========================================================
w = weather_buf.sort_values(["muni6", "date"]).copy()
gw = w.groupby("muni6", group_keys=False)

# 短期 (1-7d: t-6..t)、中期 (8-14d: t-13..t-7)、长期 (15-28d: t-27..t-14)
w["tmean_w1_7"] = gw["tmean"].transform(lambda s: s.rolling(7, min_periods=7).mean())
w["tmax_w1_7"] = gw["tmax"].transform(lambda s: s.rolling(7, min_periods=7).mean())
w["tmin_w1_7"] = gw["tmin"].transform(lambda s: s.rolling(7, min_periods=7).mean())
w["dtr_w1_7"] = w["tmax_w1_7"] - w["tmin_w1_7"]
w["humidity_w1_7"] = gw["humidity"].transform(lambda s: s.rolling(7, min_periods=7).mean())
w["precip_sum_w1_7"] = gw["precipitation"].transform(lambda s: s.rolling(7, min_periods=7).sum())

w["tmean_w8_14"] = gw["tmean"].transform(lambda s: s.shift(7).rolling(7, min_periods=7).mean())
w["tmax_w8_14"] = gw["tmax"].transform(lambda s: s.shift(7).rolling(7, min_periods=7).mean())
w["tmin_w8_14"] = gw["tmin"].transform(lambda s: s.shift(7).rolling(7, min_periods=7).mean())
w["humidity_w8_14"] = gw["humidity"].transform(lambda s: s.shift(7).rolling(7, min_periods=7).mean())
w["precip_sum_w8_14"] = gw["precipitation"].transform(lambda s: s.shift(7).rolling(7, min_periods=7).sum())

w["tmean_w15_28"] = gw["tmean"].transform(lambda s: s.shift(14).rolling(14, min_periods=14).mean())
w["humidity_w15_28"] = gw["humidity"].transform(lambda s: s.shift(14).rolling(14, min_periods=14).mean())
w["precip_sum_w15_28"] = gw["precipitation"].transform(lambda s: s.shift(14).rolling(14, min_periods=14).sum())

weather_feat_cols = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]

df = panel.merge(w[["muni6", "date"] + weather_feat_cols], on=["muni6", "date"], how="left")
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)
g = df.groupby("muni6", group_keys=False)

# =========================================================
# 3. 无泄漏三阶段分期（仅用 2010–2020 训练集计算并冻结 Q75/Q85/Q90）
# =========================================================
df["cases_ma7"] = g["cases"].transform(lambda s: s.rolling(7, min_periods=7).mean())
df["cases_ma7_lag7"] = g["cases_ma7"].shift(7)
df["growth_7d"] = (df["cases_ma7"] - df["cases_ma7_lag7"]) / np.maximum(df["cases_ma7_lag7"], 1.0)

train_mask = df["year"] <= 2020
thresh = (
    df.loc[train_mask]
    .groupby("muni6")["cases_ma7"]
    .agg(
        q75=lambda s: s.quantile(0.75),
        q85=lambda s: s.quantile(0.85),
        q90=lambda s: s.quantile(0.90),
    )
    .reset_index()
)
thresh.to_csv(rep_dir / "phase_thresholds_2010_2020.csv", index=False)
df = df.merge(thresh, on="muni6", how="left")
g = df.groupby("muni6", group_keys=False)

def assign_phase(ma7, g7, q_low, q_high):
    cond_peak = ma7 >= q_high
    cond_ramp = (ma7 >= q_low) & (ma7 < q_high) & (g7 > 0.15)
    return np.where(cond_peak, "peak", np.where(cond_ramp, "ramp_up", "baseline"))

df["phase"] = assign_phase(df["cases_ma7"], df["growth_7d"], df["q75"], df["q90"])
df["phase_q85"] = assign_phase(df["cases_ma7"], df["growth_7d"], df["q75"], df["q85"])

# =========================================================
# 4. 内生时序特征（基于每十万人日发病率，严格 <= t）
# =========================================================
for lag in [0, 1, 3, 7, 14, 21, 28]:
    df[f"inc_lag_{lag}"] = g["incidence_100k"].shift(lag)

df["inc_roll7_mean"] = g["incidence_100k"].transform(lambda s: s.rolling(7, min_periods=7).mean())
df["inc_roll14_mean"] = g["incidence_100k"].transform(lambda s: s.rolling(14, min_periods=14).mean())
df["inc_roll28_mean"] = g["incidence_100k"].transform(lambda s: s.rolling(28, min_periods=28).mean())
df["inc_roll7_std"] = g["incidence_100k"].transform(lambda s: s.rolling(7, min_periods=7).std())

inc_roll7_lag7 = df.groupby("muni6")["inc_roll7_mean"].shift(7)
df["inc_growth_7d"] = (df["inc_roll7_mean"] - inc_roll7_lag7) / (inc_roll7_lag7 + 0.1)

# 日历与周期特征
df["weekday"] = df["date"].dt.weekday
df["month"] = df["date"].dt.month
doy = df["date"].dt.dayofyear
df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)

# =========================================================
# 5. 预测目标（t+1 .. t+7 累计病例 & 逐日病例）+ 人口偏移项
# =========================================================
for h in range(1, 8):
    df[f"target_h{h}"] = g["cases"].shift(-h)
    df[f"target_lab_h{h}"] = g["lab_cases"].shift(-h)

df["target_7d_sum"] = df[[f"target_h{h}" for h in range(1, 8)]].sum(axis=1, min_count=7)
df["target_7d_sum_lab"] = df[[f"target_lab_h{h}" for h in range(1, 8)]].sum(axis=1, min_count=7)
df["target_7d_rate_100k"] = df["target_7d_sum"] / df["population"] * 100000.0
df["log_pop"] = np.log(df["population"])

# 去除首尾因 28 天滞后与 7 天未来目标产生的边界 NA 行
endo_cols = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
    "weekday", "month", "doy_sin", "doy_cos",
]
req_cols = endo_cols + weather_feat_cols + ["target_7d_sum", "cases_ma7", "growth_7d"]
model_df = df.dropna(subset=req_cols).reset_index(drop=True)

# 核查分期样本量分布
model_df["split"] = np.where(
    model_df["year"] <= 2020, "train_2010_2020",
    np.where(model_df["year"] == 2021, "val_2021", "test_2022_2023")
)

print("\n=== 2. 各城市冻结分期阈值（仅基于 2010–2020 训练集，日均 7d 病例）===")
print(thresh.round(2).to_string(index=False))

print("\n=== 3. 各划分期 × 流行阶段样本天数分布 ===")
print(pd.crosstab(model_df["split"], model_df["phase"], margins=True))

out_path = proc_dir / "features_master_8cities.parquet"
model_df.to_parquet(out_path, index=False)
print(f"\n完成！特征矩阵共 {len(model_df):,} 行 × {model_df.shape[1]} 列，已保存至 {out_path}")

