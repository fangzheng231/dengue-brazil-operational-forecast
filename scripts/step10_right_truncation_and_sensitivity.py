from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

in_dir = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

# 封版最优超参数（来自 Step 8b 滚动验证）
CFG_XGB_A = {"max_depth": 6, "learning_rate": 0.03, "n_estimators": 1200}
CFG_XGB_B = {"max_depth": 5, "learning_rate": 0.03, "n_estimators": 1200}

ENDO_HIST_COLS = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
]
CAL_COLS = ["weekday", "month", "doy_sin", "doy_cos"]
ENDO_COLS = ENDO_HIST_COLS + CAL_COLS
WEATHER_COLS = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]

def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-8) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / (np.sum(np.abs(y_true)) + eps) * 100.0)
    bias = float(np.mean(y_pred - y_true))
    return {"MAE": mae, "RMSE": rmse, "WAPE(%)": wape, "Bias": bias}

def dm_test_hac(dates: pd.Series, y_true: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray, max_lag: int = 6):
    tmp = pd.DataFrame({
        "date": dates.values,
        "err_a": np.abs(y_true - np.maximum(pred_a, 0.0)),
        "err_b": np.abs(y_true - np.maximum(pred_b, 0.0)),
    })
    daily = tmp.groupby("date", sort=True)[["err_a", "err_b"]].mean()
    d = (daily["err_a"] - daily["err_b"]).values
    n = len(d)
    if n < 20:
        return np.nan, np.nan
    d_mean = np.mean(d)
    dc = d - d_mean
    gamma0 = np.dot(dc, dc) / n
    var_hac = gamma0
    for k in range(1, min(max_lag, n - 1) + 1):
        w = 1.0 - k / (max_lag + 1.0)
        gamma_k = np.dot(dc[k:], dc[:-k]) / n
        var_hac += 2.0 * w * gamma_k
    if var_hac <= 0:
        return np.nan, np.nan
    dm_stat = d_mean / np.sqrt(var_hac / n)
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(dm_stat)))
    return float(dm_stat), float(p_val)

def fit_xgb(train_df, feat_cols, target_col, cfg):
    y_tr = train_df[target_col].values
    pop_tr = train_df["population"].values
    global_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * global_rate)
    model = XGBRegressor(
        objective="count:poisson",
        max_delta_step=1.5,
        n_estimators=cfg["n_estimators"],
        learning_rate=cfg["learning_rate"],
        max_depth=cfg["max_depth"],
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=10,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
        tree_method="hist",
    )
    model.fit(train_df[feat_cols].values, y_tr, base_margin=off_tr, verbose=False)
    return model, global_rate

def predict_xgb(model, global_rate, pred_df, feat_cols):
    off_pr = np.log(pred_df["population"].values * global_rate)
    return np.maximum(model.predict(pred_df[feat_cols].values, base_margin=off_pr), 0.0)

# =========================================================
# 读取主特征表与个案表
# =========================================================
df_ideal = pd.read_parquet(proc_dir / "features_master_8cities.parquet")
df_ideal["date"] = pd.to_datetime(df_ideal["date"]).dt.normalize()
df_ideal = df_ideal.sort_values(["muni6", "date"]).reset_index(drop=True)

city_dummies = pd.get_dummies(df_ideal["muni6"], prefix="city", dtype=float)
city_dummy_cols = list(city_dummies.columns)
df_ideal = pd.concat([df_ideal, city_dummies], axis=1)

FEAT_A = ENDO_COLS + city_dummy_cols
FEAT_B = ENDO_COLS + WEATHER_COLS + city_dummy_cols

# =========================================================
# Part 1: 逐日构建真实右截断内生特征（严格满足 DT_NOTIFIC <= t）
# =========================================================
print("=== Part 1: 正在基于 163.5 万个案重构 2010–2023 每日右截断滞后特征 ===")
events = pd.read_parquet(in_dir / "clean_confirmed_events_2010_2023.parquet")
events["onset_date"] = pd.to_datetime(events["onset_date"]).dt.normalize()
events["notif_date"] = pd.to_datetime(events["notif_date"]).dt.normalize()
events["lag_days"] = (events["notif_date"] - events["onset_date"]).dt.days

# 仅保留 lag_days <= 28 的个案（滞后 > 28 天者在 28 天回看窗口内不可见）
ev28 = events[(events["lag_days"] >= 0) & (events["lag_days"] <= 28)].copy()

cities = sorted(df_ideal["muni6"].unique())
city_to_idx = {c: i for i, c in enumerate(cities)}
full_dates = pd.date_range("2010-01-01", "2023-12-31", freq="D")
n_days = len(full_dates)
start_date = full_dates[0]

c_idx = ev28["muni6"].map(city_to_idx).values
d_idx = (ev28["onset_date"] - start_date).dt.days.values
l_idx = ev28["lag_days"].values.astype(int)

valid = (d_idx >= 0) & (d_idx < n_days)
cnt = np.zeros((len(cities), n_days, 29), dtype=np.float32)
np.add.at(cnt, (c_idx[valid], d_idx[valid], l_idx[valid]), 1.0)
# C[c, s, k] = 城市 c、发病日 s、且在 s+k 天（含）前已上报的累计病例数
cum_cnt = np.cumsum(cnt, axis=2)

# 读取完整人口表用于换算实时发病率
panel_pop = pd.read_parquet(in_dir / "master_panel_8cities_2010_2023.parquet")[["muni6", "date", "population"]]
panel_pop["date"] = pd.to_datetime(panel_pop["date"]).dt.normalize()
pop_piv = panel_pop.pivot(index="date", columns="muni6", values="population").reindex(index=full_dates, columns=cities).values

rt_frames = []
t_range = np.arange(28, n_days)
for ci, muni6 in enumerate(cities):
    # obs_cnt[i, k] = 在原点 t = t_range[i] 时，对发病日 t-k 可见的病例数 = cum_cnt[ci, t-k, k]
    obs_cnt = np.empty((len(t_range), 29), dtype=np.float32)
    for k in range(29):
        obs_cnt[:, k] = cum_cnt[ci, t_range - k, k]

    pop_vec = pop_piv[t_range, ci].astype(np.float64)
    obs_inc = obs_cnt / pop_vec[:, None] * 100000.0

    roll7_now  = obs_inc[:, 0:7].mean(axis=1)
    roll7_prev = obs_inc[:, 7:14].mean(axis=1)

    rt_df_c = pd.DataFrame({
        "muni6": muni6,
        "date": full_dates[t_range],
        "rt_persist_7d": obs_cnt[:, 0:7].sum(axis=1),
        "inc_lag_0": obs_inc[:, 0],
        "inc_lag_1": obs_inc[:, 1],
        "inc_lag_3": obs_inc[:, 3],
        "inc_lag_7": obs_inc[:, 7],
        "inc_lag_14": obs_inc[:, 14],
        "inc_lag_21": obs_inc[:, 21],
        "inc_lag_28": obs_inc[:, 28],
        "inc_roll7_mean": roll7_now,
        "inc_roll14_mean": obs_inc[:, 0:14].mean(axis=1),
        "inc_roll28_mean": obs_inc[:, 0:28].mean(axis=1),
        "inc_roll7_std": obs_inc[:, 0:7].std(axis=1, ddof=1),
        "inc_growth_7d": (roll7_now - roll7_prev) / (roll7_prev + 0.1),
    })
    rt_frames.append(rt_df_c)

rt_feats = pd.concat(rt_frames, ignore_index=True)

# 构造与 df_ideal 行严格对齐的右截断面板（仅替换内生历史列，天气/日历/目标/分期完全不变）
df_rt = df_ideal.drop(columns=ENDO_HIST_COLS).merge(rt_feats, on=["muni6", "date"], how="inner")
assert len(df_rt) == len(df_ideal), f"对齐行数不一致: {len(df_rt)} vs {len(df_ideal)}"

# 核查右截断完整性（近期滞后被截断的比例）
comp_0 = df_rt["inc_lag_0"].sum() / df_ideal["inc_lag_0"].sum() * 100
comp_3 = df_rt["inc_lag_3"].sum() / df_ideal["inc_lag_3"].sum() * 100
comp_7 = df_rt["inc_lag_7"].sum() / df_ideal["inc_lag_7"].sum() * 100
print(f"右截断特征实时完整度核查 | 当日(lag0): {comp_0:.1f}% | 3日前(lag3): {comp_3:.1f}% | 7日前(lag7): {comp_7:.1f}%")

# =========================================================
# Part 2: 双轨右截断实验（Ideal vs Naive Deployment vs Delay-aware Training）
# =========================================================
print("\n=== Part 2: 运行双轨右截断报迟对比实验（2022–2023 独立测试集）===")
tr_ideal = df_ideal[df_ideal["year"] <= 2021]
te_ideal = df_ideal[df_ideal["year"] >= 2022].reset_index(drop=True)
tr_rt    = df_rt[df_rt["year"] <= 2021]
te_rt    = df_rt[df_rt["year"] >= 2022].reset_index(drop=True)

y_test = te_ideal["target_7d_sum"].values
mask_base = te_ideal["phase"].values == "baseline"
mask_ramp = te_ideal["phase"].values == "ramp_up"
mask_peak = te_ideal["phase"].values == "peak"

# 1. Ideal 模型（结算训练）
m_ideal_a, r_ia = fit_xgb(tr_ideal, FEAT_A, "target_7d_sum", CFG_XGB_A)
m_ideal_b, r_ib = fit_xgb(tr_ideal, FEAT_B, "target_7d_sum", CFG_XGB_B)

# 2. Delay-aware 模型（右截断训练）
m_delay_a, r_da = fit_xgb(tr_rt, FEAT_A, "target_7d_sum", CFG_XGB_A)
m_delay_b, r_db = fit_xgb(tr_rt, FEAT_B, "target_7d_sum", CFG_XGB_B)

rt_preds = {
    "Persistence7d_Ideal":       te_ideal.groupby("muni6")["cases"].transform(lambda s: s.rolling(7, min_periods=1).sum()).values,
    "Persistence7d_RightTrunc":  te_rt["rt_persist_7d"].values,
    "Ideal_XGB_A":               predict_xgb(m_ideal_a, r_ia, te_ideal, FEAT_A),
    "Ideal_XGB_B":               predict_xgb(m_ideal_b, r_ib, te_ideal, FEAT_B),
    "NaiveDeploy_XGB_A":         predict_xgb(m_ideal_a, r_ia, te_rt,    FEAT_A),
    "NaiveDeploy_XGB_B":         predict_xgb(m_ideal_b, r_ib, te_rt,    FEAT_B),
    "DelayAware_XGB_A":          predict_xgb(m_delay_a, r_da, te_rt,    FEAT_A),
    "DelayAware_XGB_B":          predict_xgb(m_delay_b, r_db, te_rt,    FEAT_B),
}
# 修正 Persistence7d_Ideal 使用完整 7d 滚和（跨年边界不截断）
df_ideal_p7 = df_ideal.groupby("muni6")["cases"].transform(lambda s: s.rolling(7, min_periods=7).sum())
rt_preds["Persistence7d_Ideal"] = df_ideal_p7[df_ideal["year"] >= 2022].values

rt_rows = []
for name, pred in rt_preds.items():
    ma = calc_metrics(y_test, pred)
    mb = calc_metrics(y_test[mask_base], pred[mask_base])
    mr = calc_metrics(y_test[mask_ramp], pred[mask_ramp])
    mp = calc_metrics(y_test[mask_peak], pred[mask_peak])
    rt_rows.append({
        "Setting_Model": name,
        "All_MAE": ma["MAE"], "All_WAPE(%)": ma["WAPE(%)"], "All_Bias": ma["Bias"],
        "Base_WAPE(%)": mb["WAPE(%)"], "Ramp_WAPE(%)": mr["WAPE(%)"], "Peak_WAPE(%)": mp["WAPE(%)"],
    })
rt_res_df = pd.DataFrame(rt_rows)
rt_res_df.to_csv(rep_dir / "step10_right_truncation_results.csv", index=False)
print(rt_res_df.round(2).to_string(index=False))

print("\n--- 右截断场景下 Model B vs Model A 及 DelayAware vs NaiveDeploy 的 DM 检验 ---")
dm_rt_rows = []
comparisons = [
    ("Ideal: B vs A",        "Ideal_XGB_A",       "Ideal_XGB_B"),
    ("NaiveDeploy: B vs A",  "NaiveDeploy_XGB_A", "NaiveDeploy_XGB_B"),
    ("DelayAware: B vs A",   "DelayAware_XGB_A",  "DelayAware_XGB_B"),
    ("DelayAware vs Naive (B)", "NaiveDeploy_XGB_B", "DelayAware_XGB_B"),
]
for label, k1, k2 in comparisons:
    for scope, mask in [("All", np.ones(len(te_ideal), dtype=bool)), ("Ramp_up", mask_ramp), ("Peak", mask_peak)]:
        stat, pval = dm_test_hac(te_ideal.loc[mask, "date"], y_test[mask], rt_preds[k1][mask], rt_preds[k2][mask], max_lag=6)
        w1 = calc_metrics(y_test[mask], rt_preds[k1][mask])["WAPE(%)"]
        w2 = calc_metrics(y_test[mask], rt_preds[k2][mask])["WAPE(%)"]
        dm_rt_rows.append({
            "Comparison": label, "Scope": scope,
            "WAPE_1(%)": w1, "WAPE_2(%)": w2, "Delta": w2 - w1,
            "DM_stat": stat, "p_value": pval,
        })
dm_rt_df = pd.DataFrame(dm_rt_rows)
dm_rt_df.to_csv(rep_dir / "step10_right_truncation_dm.csv", index=False)
print(dm_rt_df.round(4).to_string(index=False))

# 保存右截断预测明细供 Figure 5 绘图
out_rt = te_ideal[["muni6", "city", "date", "phase", "phase_q85", "target_7d_sum"]].copy()
for k, v in rt_preds.items():
    out_rt[f"pred_{k}"] = v
out_rt.to_parquet(proc_dir / "test_predictions_right_truncation.parquet", index=False)

# =========================================================
# Part 3: 敏感性分析 2a — 仅实验室确诊病例（CRITERIO=1）
# =========================================================
print("\n=== Part 3: 敏感性分析 2a — 仅实验室确诊病例（CRITERIO=1）===")
panel_raw = pd.read_parquet(in_dir / "master_panel_8cities_2010_2023.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
panel_raw["date"] = pd.to_datetime(panel_raw["date"]).dt.normalize()
panel_raw["inc_lab_100k"] = panel_raw["lab_cases"] / panel_raw["population"] * 100000.0
gl = panel_raw.groupby("muni6", group_keys=False)

for lag in [0, 1, 3, 7, 14, 21, 28]:
    panel_raw[f"inc_lag_{lag}"] = gl["inc_lab_100k"].shift(lag)
panel_raw["inc_roll7_mean"]  = gl["inc_lab_100k"].transform(lambda s: s.rolling(7, min_periods=7).mean())
panel_raw["inc_roll14_mean"] = gl["inc_lab_100k"].transform(lambda s: s.rolling(14, min_periods=14).mean())
panel_raw["inc_roll28_mean"] = gl["inc_lab_100k"].transform(lambda s: s.rolling(28, min_periods=28).mean())
panel_raw["inc_roll7_std"]   = gl["inc_lab_100k"].transform(lambda s: s.rolling(7, min_periods=7).std())
l_roll7_lag7 = panel_raw.groupby("muni6")["inc_roll7_mean"].shift(7)
panel_raw["inc_growth_7d"]   = (panel_raw["inc_roll7_mean"] - l_roll7_lag7) / (l_roll7_lag7 + 0.1)
panel_raw["lab_persist_7d"]  = gl["lab_cases"].transform(lambda s: s.rolling(7, min_periods=7).sum())

df_lab = df_ideal.drop(columns=ENDO_HIST_COLS).merge(
    panel_raw[["muni6", "date", "lab_persist_7d"] + ENDO_HIST_COLS],
    on=["muni6", "date"], how="inner"
)
tr_lab = df_lab[df_lab["year"] <= 2021]
te_lab = df_lab[df_lab["year"] >= 2022].reset_index(drop=True)
y_lab = te_lab["target_7d_sum_lab"].values

m_lab_a, r_la = fit_xgb(tr_lab, FEAT_A, "target_7d_sum_lab", CFG_XGB_A)
m_lab_b, r_lb = fit_xgb(tr_lab, FEAT_B, "target_7d_sum_lab", CFG_XGB_B)
p_lab_p = te_lab["lab_persist_7d"].values
p_lab_a = predict_xgb(m_lab_a, r_la, te_lab, FEAT_A)
p_lab_b = predict_xgb(m_lab_b, r_lb, te_lab, FEAT_B)

lab_rows = []
for name, p in [("Lab_Persistence7d", p_lab_p), ("Lab_XGB_ModelA", p_lab_a), ("Lab_XGB_ModelB", p_lab_b)]:
    ma = calc_metrics(y_lab, p)
    mr = calc_metrics(y_lab[mask_ramp], p[mask_ramp])
    mp = calc_metrics(y_lab[mask_peak], p[mask_peak])
    lab_rows.append({
        "Model": name, "All_MAE": ma["MAE"], "All_WAPE(%)": ma["WAPE(%)"],
        "Ramp_WAPE(%)": mr["WAPE(%)"], "Peak_WAPE(%)": mp["WAPE(%)"],
    })
lab_df = pd.DataFrame(lab_rows)
print(lab_df.round(2).to_string(index=False))
for scope, mask in [("All", np.ones(len(te_lab), dtype=bool)), ("Ramp_up", mask_ramp), ("Peak", mask_peak)]:
    st, pv = dm_test_hac(te_lab.loc[mask, "date"], y_lab[mask], p_lab_a[mask], p_lab_b[mask], max_lag=6)
    print(f"  Lab-only DM (B vs A) [{scope:7s}]: DM={st:+.3f}, p={pv:.4f}")

# =========================================================
# Part 4: 敏感性分析 2b — 分期阈值 Q85 替代 Q90
# =========================================================
print("\n=== Part 4: 敏感性分析 2b — 高峰阈值 Q85 vs Q90 稳健性对比 ===")
q85_rows = []
for thresh_col, label in [("phase", "Q90_Main"), ("phase_q85", "Q85_Sens")]:
    for ph in ["ramp_up", "peak"]:
        m = te_ideal[thresh_col].values == ph
        wp = calc_metrics(y_test[m], rt_preds["Persistence7d_Ideal"][m])["WAPE(%)"]
        wa = calc_metrics(y_test[m], rt_preds["Ideal_XGB_A"][m])["WAPE(%)"]
        wb = calc_metrics(y_test[m], rt_preds["Ideal_XGB_B"][m])["WAPE(%)"]
        st, pv = dm_test_hac(te_ideal.loc[m, "date"], y_test[m], rt_preds["Ideal_XGB_A"][m], rt_preds["Ideal_XGB_B"][m], max_lag=6)
        q85_rows.append({
            "Threshold": label, "Phase": ph, "N_days": int(m.sum()),
            "Persist_WAPE": wp, "XGB_A_WAPE": wa, "XGB_B_WAPE": wb,
            "Delta_B_A": wb - wa, "DM_stat": st, "p_value": pv,
        })
q85_df = pd.DataFrame(q85_rows)
print(q85_df.round(3).to_string(index=False))

lab_df.to_csv(rep_dir / "step10_sensitivity_lab.csv", index=False)
q85_df.to_csv(rep_dir / "step10_sensitivity_q85.csv", index=False)
print("\n完成！Step 10 全部报表与预测明细已保存至 outputs/reports/ 与 data/processed/")
