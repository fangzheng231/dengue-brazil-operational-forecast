from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import xgboost as xgb

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2026)

# 6 项可迁移静态地理与气候先验 (替代城市独热编码)
CITY_PRIORS = {
    "130260": (-3.1190, -60.0217, 1, 0, 0),  # Manaus (Af - Tropical)
    "230440": (-3.7172, -38.5433, 0, 1, 0),  # Fortaleza (As - Savanna/Dry)
    "261160": (-8.0476, -34.8770, 1, 0, 0),  # Recife (Am - Tropical)
    "310620": (-19.9167, -43.9345, 0, 0, 1), # Belo Horizonte (Cwa - Subtropical)
    "330455": (-22.9068, -43.1729, 0, 1, 0), # Rio de Janeiro (Aw - Savanna)
    "355030": (-23.5505, -46.6333, 0, 0, 1), # Sao Paulo (Cfa - Subtropical)
    "520870": (-16.6869, -49.2648, 0, 1, 0), # Goiania (Aw - Savanna)
    "530010": (-15.7975, -47.8919, 0, 1, 0), # Brasilia (Aw - Savanna)
}

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def boot_city_stratified(df_eval, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_eval))
    city_blocks = []
    for _, idx in df_eval.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        city_blocks.append([idx[i:i+block_len] for i in range(0, len(idx), block_len)])
    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = [blocks[k] for blocks in city_blocks for k in rng.integers(0, len(blocks), size=len(blocks))]
        vals[b] = float(stat_fn(df_eval.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_val = max(float(2.0 * min(np.mean(vals <= 0.0), np.mean(vals >= 0.0))), 1.0 / (B + 1.0))
    return obs, float(lo), float(hi), p_val

def boot_single_city(df_city, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_city))
    n = len(df_city)
    blocks = [np.arange(i, min(i + block_len, n)) for i in range(0, n, block_len)]
    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = [blocks[k] for k in rng.integers(0, len(blocks), size=len(blocks))]
        vals[b] = float(stat_fn(df_city.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return obs, float(lo), float(hi)

def run_u7_nb_conformal(df, pred_col, embargo_d=35, win_len=90, eps=10.0):
    n = len(df)
    lo_arr, hi_arr = np.zeros(n), np.zeros(n)
    y_all = df["target_7d_sum"].values.astype(float)
    mu_all = np.maximum(df[pred_col].values.astype(float), 0.0)
    q_init = float(np.quantile(np.abs(y_all[:min(300, n)] - mu_all[:min(300, n)]) / np.sqrt(np.maximum(mu_all[:min(300, n)], eps)), 0.95))

    for _, idx in df.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        s_buf = [q_init] * win_len
        ym_buf, mm_buf = [], []
        for pos, i in enumerate(idx):
            if pos >= embargo_d:
                j = idx[pos - embargo_d]
                ym_buf.append(y_all[j])
                mm_buf.append(mu_all[j])
                ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
                phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
                s_buf.append(abs(y_all[j] - mu_all[j]) / np.sqrt(mu_all[j] + phi * (mu_all[j] ** 2) + eps))
            ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
            phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
            rad = float(np.quantile(s_buf[-win_len:], 0.95)) * np.sqrt(mu_all[i] + phi * (mu_all[i] ** 2) + eps)
            lo_arr[i] = max(mu_all[i] - rad, 0.0)
            hi_arr[i] = mu_all[i] + rad
    return lo_arr, hi_arr

# =========================================================
# 1. 加载特征表与 M2 域内基准预测
# =========================================================
df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
df["date"] = pd.to_datetime(df["date"])
df["muni6"] = df["muni6"].astype(str)
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)

pop_col = next(c for c in df.columns if c.lower() in ("pop", "population", "pop_est", "pop_2022"))

# 注入 6 项可迁移静态先验
df["prior_lat"]         = df["muni6"].map(lambda k: CITY_PRIORS[k][0])
df["prior_lon"]         = df["muni6"].map(lambda k: CITY_PRIORS[k][1])
df["prior_tropical"]    = df["muni6"].map(lambda k: CITY_PRIORS[k][2])
df["prior_savanna"]     = df["muni6"].map(lambda k: CITY_PRIORS[k][3])
df["prior_subtropical"] = df["muni6"].map(lambda k: CITY_PRIORS[k][4])
df["prior_log_pop"]     = np.log(np.maximum(df[pop_col].values.astype(float), 1.0))

static_priors = ["prior_lat", "prior_lon", "prior_tropical", "prior_savanna", "prior_subtropical", "prior_log_pop"]

# 严格筛选 M2 右截断特征（排除结算病例滞后、nowcast特征、目标列、城市独热编码）
num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
rt_cols = [c for c in num_cols if any(k in c.lower() for k in ("rt_", "trunc_", "asof_")) and "nowcast" not in c.lower()]
cal_cols = [c for c in num_cols if any(k in c.lower() for k in ("sin", "cos", "month", "doy", "dow", "week")) and "target" not in c.lower()]
w_cols = [c for c in num_cols if any(k in c.lower() for k in ("tmean", "tmax", "tmin", "rh", "precip")) and "_w" in c.lower() and "dlnm" not in c.lower()]

feat_cols = list(dict.fromkeys(rt_cols + cal_cols + w_cols + static_priors))
print(f"=== [V4.0 E5/E6 Real-Time LOCO-CV] 选用特征数: {len(feat_cols)} (RT={len(rt_cols)}, Cal={len(cal_cols)}, Weather={len(w_cols)}, Priors=6) ===")

df_valid = df[df["target_7d_sum"].notna()].copy()
tr_all = df_valid[(df_valid["date"] >= "2010-02-01") & (df_valid["date"] <= "2021-12-31")].copy()
te_all = df_valid[(df_valid["date"] >= "2022-01-01") & (df_valid["date"] <= "2023-12-31")].copy().reset_index(drop=True)

# =========================================================
# 2. 8 折 LOCO-CV：E5 (零样本) 与 E6 (1 年少样本重训)
# =========================================================
te_all["pred_E5_M2_LOCO_ZS"] = np.nan
te_all["pred_E6_M2_LOCO_FS"] = np.nan

xgb_params = dict(
    objective="count:poisson",
    n_estimators=400,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    min_child_weight=5,
    random_state=42,
    n_jobs=-1,
    tree_method="hist",
)

for muni6 in sorted(CITY_PRIORS.keys()):
    te_mask = te_all["muni6"] == muni6
    te_sub = te_all.loc[te_mask]

    # E5: Zero-Shot (训练期完全剔除目标城)
    tr_zs = tr_all[tr_all["muni6"] != muni6]
    r_zs = float(tr_zs["target_7d_sum"].sum() / tr_zs[pop_col].sum())
    m_zs = xgb.XGBRegressor(**xgb_params)
    m_zs.fit(tr_zs[feat_cols], tr_zs["target_7d_sum"].values, base_margin=np.log(np.maximum(tr_zs[pop_col].values * r_zs, 1e-6)))
    te_all.loc[te_mask, "pred_E5_M2_LOCO_ZS"] = np.maximum(
        m_zs.predict(te_sub[feat_cols], base_margin=np.log(np.maximum(te_sub[pop_col].values * r_zs, 1e-6))), 0.0
    )

    # E6: Few-Shot (并入目标城 2021 年 1 年数据联合重训)
    tr_fs = tr_all[(tr_all["muni6"] != muni6) | ((tr_all["muni6"] == muni6) & (tr_all["date"] >= "2021-01-01"))]
    r_fs = float(tr_fs["target_7d_sum"].sum() / tr_fs[pop_col].sum())
    m_fs = xgb.XGBRegressor(**xgb_params)
    m_fs.fit(tr_fs[feat_cols], tr_fs["target_7d_sum"].values, base_margin=np.log(np.maximum(tr_fs[pop_col].values * r_fs, 1e-6)))
    te_all.loc[te_mask, "pred_E6_M2_LOCO_FS"] = np.maximum(
        m_fs.predict(te_sub[feat_cols], base_margin=np.log(np.maximum(te_sub[pop_col].values * r_fs, 1e-6))), 0.0
    )

# 合并已有 M2 域内延迟感知基准与 phase
m_ref = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet")[["muni6", "date", "city", "phase", "pred_M2_DelayAware_XGB"]].copy()
m_ref["date"] = pd.to_datetime(m_ref["date"])
m_ref["muni6"] = m_ref["muni6"].astype(str)

eval_df = te_all[["muni6", "date", "target_7d_sum", "pred_E5_M2_LOCO_ZS", "pred_E6_M2_LOCO_FS"]].merge(
    m_ref, on=["muni6", "date"], how="inner"
).sort_values(["muni6", "date"]).reset_index(drop=True)

eval_df.to_parquet(proc_dir / "v4_e5_e6_realtime_loco_predictions.parquet", index=False)

# =========================================================
# 3. 逐城市与汇总 95% Block Bootstrap CI + Holm 校正
# =========================================================
city_rows = []
for muni6, g in eval_df.groupby("muni6", sort=True):
    g = g.reset_index(drop=True)
    cname = g["city"].iloc[0]
    m2_o, m2_l, m2_h = boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values))
    e5_o, e5_l, e5_h = boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values))
    e6_o, e6_l, e6_h = boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E6_M2_LOCO_FS"].values))
    d5_o, d5_l, d5_h = boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values) - wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values))
    d6_o, d6_l, d6_h = boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E6_M2_LOCO_FS"].values) - wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values))
    city_rows.append({
        "City": cname,
        "M2_InDomain": f"{m2_o:.2f}% ({m2_l:.2f}–{m2_h:.2f})",
        "E5_ZeroShot": f"{e5_o:.2f}% ({e5_l:.2f}–{e5_h:.2f})",
        "E6_FewShot_1yr": f"{e6_o:.2f}% ({e6_l:.2f}–{e6_h:.2f})",
        "E5_minus_M2": f"{d5_o:+.2f}% ({d5_l:+.2f} to {d5_h:+.2f})",
        "E6_minus_E5": f"{d6_o:+.2f}% ({d6_l:+.2f} to {d6_h:+.2f})",
    })

city_df = pd.DataFrame(city_rows)
city_df.to_csv(rep_dir / "v4_e5_e6_realtime_loco_city.csv", index=False)
print("\n--- 逐城市伪实时右截断 LOCO-CV (E5 零样本 / E6 少样本 vs M2 域内) ---")
print(city_df.to_string(index=False))

# 汇总 Micro/Macro-WAPE 与配对检验
m2_mic, m2_ml, m2_mh, _ = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values))
e5_mic, e5_ml, e5_mh, _ = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values))
e6_mic, e6_ml, e6_mh, _ = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E6_M2_LOCO_FS"].values))

d_e5_m2, l1, h1, p1 = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values) - wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values))
d_e6_e5, l2, h2, p2 = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E6_M2_LOCO_FS"].values) - wape_fn(d["target_7d_sum"].values, d["pred_E5_M2_LOCO_ZS"].values))
d_e6_m2, l3, h3, p3 = boot_city_stratified(eval_df, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_E6_M2_LOCO_FS"].values) - wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values))

pair_df = pd.DataFrame([
    {"Contrast": "E5 (RT Zero-Shot) - M2 (RT In-Domain) Micro-WAPE (pp)", "Diff": d_e5_m2, "CI_Low": l1, "CI_High": h1, "p_raw": p1},
    {"Contrast": "E6 (RT Few-Shot 1yr) - E5 (RT Zero-Shot) Micro-WAPE (pp)", "Diff": d_e6_e5, "CI_Low": l2, "CI_High": h2, "p_raw": p2},
    {"Contrast": "E6 (RT Few-Shot 1yr) - M2 (RT In-Domain) Micro-WAPE (pp)", "Diff": d_e6_m2, "CI_Low": l3, "CI_High": h3, "p_raw": p3},
])
order = np.argsort(pair_df["p_raw"].values)
adj, rmax = np.empty(len(pair_df)), 0.0
for rank, pos in enumerate(order):
    rmax = max(rmax, min(1.0, pair_df["p_raw"].iloc[pos] * (len(pair_df) - rank)))
    adj[pos] = rmax
pair_df["p_holm"] = adj
pair_df.to_csv(rep_dir / "v4_e5_e6_realtime_loco_paired.csv", index=False)

print(f"\n  Pooled Micro-WAPE -> M2 In-Domain: {m2_mic:.2f}% ({m2_ml:.2f}–{m2_mh:.2f}) | E5 Zero-Shot: {e5_mic:.2f}% ({e5_ml:.2f}–{e5_mh:.2f}) | E6 Few-Shot: {e6_mic:.2f}% ({e6_ml:.2f}–{e6_mh:.2f})")
for _, r in pair_df.iterrows():
    print(f"  {r['Contrast']:<58} | Diff={r['Diff']:+.2f} (95% CI: {r['CI_Low']:+.2f} to {r['CI_High']:+.2f}) | p_holm={r['p_holm']:.4f}")

# =========================================================
# 4. 终极闭环：在 E5 (未见城市 + 实时报迟) 上叠加 U7 (35d 负二项共形)
# =========================================================
lo_e5, hi_e5 = run_u7_nb_conformal(eval_df, "pred_E5_M2_LOCO_ZS", embargo_d=35)
yt = eval_df["target_7d_sum"].values
m_pk = eval_df["phase"].values == "peak"
cov_all = float(np.mean((yt >= lo_e5) & (yt <= hi_e5)) * 100.0)
cov_pk  = float(np.mean((yt[m_pk] >= lo_e5[m_pk]) & (yt[m_pk] <= hi_e5[m_pk])) * 100.0)
wink_e5 = float(np.mean(winkler_vec(yt, lo_e5, hi_e5)))
print(f"\n=== [E5-NB 终极三重压力测试: 未见城市 + 实时报迟 + 35d成熟期 U7] ===")
print(f"  All_Cov={cov_all:.2f}% | Peak_Cov={cov_pk:.2f}% | MeanW={np.mean(hi_e5-lo_e5):.2f} | MedW={np.median(hi_e5-lo_e5):.2f} | Winkler_95={wink_e5:.2f}")
print("\nE5/E6 伪实时跨城市联合验证完成！结果已保存至 outputs/reports/v4_e5_e6_*.csv")
