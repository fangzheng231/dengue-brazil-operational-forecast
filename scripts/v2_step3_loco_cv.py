from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

# 可提前获取的城市静态先验属性（不依赖任何本地历史病例）
CITY_STATIC = {
    "130260": {"lat": -3.1190,  "lon": -60.0217, "clim_trop": 1.0, "clim_sav": 0.0, "clim_sub": 0.0}, # Manaus (Af)
    "230440": {"lat": -3.7319,  "lon": -38.5267, "clim_trop": 0.0, "clim_sav": 1.0, "clim_sub": 0.0}, # Fortaleza (As)
    "261160": {"lat": -8.0476,  "lon": -34.8770, "clim_trop": 1.0, "clim_sav": 0.0, "clim_sub": 0.0}, # Recife (Am)
    "310620": {"lat": -19.9167, "lon": -43.9345, "clim_trop": 0.0, "clim_sav": 0.0, "clim_sub": 1.0}, # Belo Horizonte (Cwa)
    "330455": {"lat": -22.9068, "lon": -43.1729, "clim_trop": 0.0, "clim_sav": 1.0, "clim_sub": 0.0}, # Rio (Aw)
    "355030": {"lat": -23.5505, "lon": -46.6333, "clim_trop": 0.0, "clim_sav": 0.0, "clim_sub": 1.0}, # Sao Paulo (Cfa)
    "520870": {"lat": -16.6869, "lon": -49.2648, "clim_trop": 0.0, "clim_sav": 1.0, "clim_sub": 0.0}, # Goiania (Aw)
    "530010": {"lat": -15.7939, "lon": -47.8828, "clim_trop": 0.0, "clim_sav": 1.0, "clim_sub": 0.0}, # Brasilia (Aw)
}

ENDO_HIST_COLS = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
]
CAL_COLS = ["weekday", "month", "doy_sin", "doy_cos"]
WEATHER_COLS = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]
STATIC_COLS = ["lat", "lon", "clim_trop", "clim_sav", "clim_sub", "log_pop"]

def calc_wape_mae(y_true, y_pred):
    yt = np.asarray(y_true, dtype=float)
    yp = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    wape = float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)
    mae  = float(np.mean(np.abs(yt - yp)))
    return wape, mae

def fit_xgb_loco(tr_df, feat_cols, n_est=1000):
    y_tr = tr_df["target_7d_sum"].values
    pop_tr = tr_df["population"].values
    g_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * g_rate)
    m = XGBRegressor(
        objective="count:poisson", max_delta_step=1.5,
        n_estimators=n_est, learning_rate=0.03, max_depth=5,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=10, reg_lambda=1.0,
        random_state=42, n_jobs=-1, tree_method="hist",
    )
    m.fit(tr_df[feat_cols].values, y_tr, base_margin=off_tr, verbose=False)
    return m, g_rate

def pred_xgb_loco(m, g_rate, df, feat_cols):
    off = np.log(df["population"].values * g_rate)
    return np.maximum(m.predict(df[feat_cols].values, base_margin=off), 0.0)

print("=== [V2-Step 3] 运行 8 折 Leave-One-City-Out (LOCO-CV) 跨城市泛化实验 ===")
df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
df["date"] = pd.to_datetime(df["date"]).dt.normalize()
df["log_pop"] = np.log(df["population"].values)

for k in ["lat", "lon", "clim_trop", "clim_sav", "clim_sub"]:
    df[k] = df["muni6"].map(lambda c: CITY_STATIC[c][k])

FEAT_LOCO = ENDO_HIST_COLS + CAL_COLS + WEATHER_COLS + STATIC_COLS
city_dummy_cols = [c for c in df.columns if c.startswith("city_")]
FEAT_INDOMAIN = ENDO_HIST_COLS + CAL_COLS + WEATHER_COLS + city_dummy_cols

# 先训练 In-Domain Global 上限（8 城联合 2010–2021）
tr_all = df[df["year"] <= 2021]
te_all = df[df["year"] >= 2022]
m_in, r_in = fit_xgb_loco(tr_all, FEAT_INDOMAIN, n_est=1200)

# 8 折 LOCO 循环
rows = []
loco_preds_list = []

for muni6 in sorted(df["muni6"].unique()):
    city_name = df.loc[df["muni6"] == muni6, "city"].iloc[0]

    # 1. Zero-shot：仅用其余 7 个城市的 2010–2021 数据训练
    tr_7 = df[(df["muni6"] != muni6) & (df["year"] <= 2021)]
    te_c = df[(df["muni6"] == muni6) & (df["year"] >= 2022)].copy()
    y_te = te_c["target_7d_sum"].values

    m_zs, r_zs = fit_xgb_loco(tr_7, FEAT_LOCO, n_est=1000)
    p_zs = pred_xgb_loco(m_zs, r_zs, te_c, FEAT_LOCO)

    # 2. Few-shot（1 年本地校准）：利用留出城市 2021 年数据做比例校准 + 联合微调
    cal_c = df[(df["muni6"] == muni6) & (df["year"] == 2021)]
    tr_fs = pd.concat([tr_7, cal_c], ignore_index=True)
    m_fs, r_fs = fit_xgb_loco(tr_fs, FEAT_LOCO, n_est=1000)
    p_fs = pred_xgb_loco(m_fs, r_fs, te_c, FEAT_LOCO)

    # 3. 参照：In-Domain Global 与 7天 Persistence
    p_in = pred_xgb_loco(m_in, r_in, te_c, FEAT_INDOMAIN)
    p_ps = te_c["cases_roll7_sum"].values if "cases_roll7_sum" in te_c.columns else (te_c["inc_roll7_mean"].values * 7.0 * te_c["population"].values / 100000.0)

    w_ps, _    = calc_wape_mae(y_te, p_ps)
    w_in, _    = calc_wape_mae(y_te, p_in)
    w_zs, m_zs_mae = calc_wape_mae(y_te, p_zs)
    w_fs, m_fs_mae = calc_wape_mae(y_te, p_fs)

    rows.append({
        "City": city_name,
        "Persist_WAPE(%)": w_ps,
        "InDomain_Global_WAPE(%)": w_in,
        "LOCO_ZeroShot_WAPE(%)": w_zs,
        "LOCO_ZeroShot_MAE": m_zs_mae,
        "LOCO_FewShot1yr_WAPE(%)": w_fs,
        "LOCO_FewShot1yr_MAE": m_fs_mae,
        "Gap_ZS_vs_InDomain": w_zs - w_in,
    })

    te_c["pred_loco_zs"] = p_zs
    te_c["pred_loco_fs"] = p_fs
    te_c["pred_indomain"] = p_in
    loco_preds_list.append(te_c[["muni6", "city", "date", "phase", "target_7d_sum", "pred_loco_zs", "pred_loco_fs", "pred_indomain"]])
    print(f"  Fold {city_name:<15} | Zero-Shot WAPE={w_zs:5.2f}% | Few-Shot(1yr)={w_fs:5.2f}% | In-Domain={w_in:5.2f}% | Persist={w_ps:5.2f}%")

loco_df = pd.DataFrame(rows)
loco_all_pred = pd.concat(loco_preds_list, ignore_index=True)

# 计算 Macro-Average 与 Micro-Average
micro_zs, _ = calc_wape_mae(loco_all_pred["target_7d_sum"], loco_all_pred["pred_loco_zs"])
micro_fs, _ = calc_wape_mae(loco_all_pred["target_7d_sum"], loco_all_pred["pred_loco_fs"])
micro_in, _ = calc_wape_mae(loco_all_pred["target_7d_sum"], loco_all_pred["pred_indomain"])

summary_rows = pd.DataFrame([
    {
        "City": "Macro-Average (8 Cities)",
        "Persist_WAPE(%)": loco_df["Persist_WAPE(%)"].mean(),
        "InDomain_Global_WAPE(%)": loco_df["InDomain_Global_WAPE(%)"].mean(),
        "LOCO_ZeroShot_WAPE(%)": loco_df["LOCO_ZeroShot_WAPE(%)"].mean(),
        "LOCO_ZeroShot_MAE": loco_df["LOCO_ZeroShot_MAE"].mean(),
        "LOCO_FewShot1yr_WAPE(%)": loco_df["LOCO_FewShot1yr_WAPE(%)"].mean(),
        "LOCO_FewShot1yr_MAE": loco_df["LOCO_FewShot1yr_MAE"].mean(),
        "Gap_ZS_vs_InDomain": loco_df["Gap_ZS_vs_InDomain"].mean(),
    },
    {
        "City": "Micro-Average (Pooled)",
        "Persist_WAPE(%)": np.nan,
        "InDomain_Global_WAPE(%)": micro_in,
        "LOCO_ZeroShot_WAPE(%)": micro_zs,
        "LOCO_ZeroShot_MAE": np.mean(np.abs(loco_all_pred["target_7d_sum"] - loco_all_pred["pred_loco_zs"])),
        "LOCO_FewShot1yr_WAPE(%)": micro_fs,
        "LOCO_FewShot1yr_MAE": np.mean(np.abs(loco_all_pred["target_7d_sum"] - loco_all_pred["pred_loco_fs"])),
        "Gap_ZS_vs_InDomain": micro_zs - micro_in,
    }
])

out_df = pd.concat([loco_df, summary_rows], ignore_index=True)
out_df.to_csv(rep_dir / "v2_loco_cv_results.csv", index=False)
loco_all_pred.to_parquet(proc_dir / "v2_loco_predictions.parquet", index=False)

print("\n=== 8 折 LOCO-CV 跨城市泛化汇总（2022–2023 测试集）===")
print(out_df.round(2).to_string(index=False))
print("\n完成！结果已保存至 outputs/reports/v2_loco_cv_results.csv")
