from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import stats
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(proc_dir / "features_master_8cities.parquet")
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)

city_dummies = pd.get_dummies(df["muni6"], prefix="city", dtype=float)
city_dummy_cols = list(city_dummies.columns)
df = pd.concat([df, city_dummies], axis=1)

ENDO_HIST_COLS = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
]
CAL_COLS = ["weekday", "month", "doy_sin", "doy_cos"]
ENDO_COLS = ENDO_HIST_COLS + CAL_COLS

W_SHORT = ["tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7"]
W_MID   = ["tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14"]
W_LONG  = ["tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28"]
WEATHER_COLS = W_SHORT + W_MID + W_LONG

FEAT_A = ENDO_COLS + city_dummy_cols
FEAT_B = ENDO_COLS + WEATHER_COLS + city_dummy_cols

# 封版最优超参数（来自 Step 8b 2017–2021 滚动验证）
CFG_XGB_A = {"max_depth": 6, "learning_rate": 0.03, "n_estimators": 1200}
CFG_XGB_B = {"max_depth": 5, "learning_rate": 0.03, "n_estimators": 1200}
CFG_LGBM  = {"max_depth": 6, "num_leaves": 31, "learning_rate": 0.05, "n_estimators": 800}

def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-8) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / (np.sum(np.abs(y_true)) + eps) * 100.0)
    return {"MAE": mae, "RMSE": rmse, "WAPE(%)": wape}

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

def fit_xgb(train_df, pred_df, feat_cols, target_col, cfg):
    y_tr = train_df[target_col].values
    pop_tr = train_df["population"].values
    pop_pr = pred_df["population"].values
    global_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * global_rate)
    off_pr = np.log(pop_pr * global_rate)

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
    preds = np.maximum(model.predict(pred_df[feat_cols].values, base_margin=off_pr), 0.0)
    return model, preds

def fit_lgbm(train_df, pred_df, feat_cols, target_col, cfg):
    y_tr = train_df[target_col].values
    pop_tr = train_df["population"].values
    pop_pr = pred_df["population"].values
    global_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * global_rate)
    off_pr = np.log(pop_pr * global_rate)

    model = LGBMRegressor(
        objective="poisson",
        poisson_max_delta_step=1.5,
        n_estimators=cfg["n_estimators"],
        learning_rate=cfg["learning_rate"],
        max_depth=cfg["max_depth"],
        num_leaves=cfg["num_leaves"],
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_samples=30,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    model.fit(train_df[feat_cols].values, y_tr, init_score=off_tr)
    raw = model.predict(pred_df[feat_cols].values, raw_score=True)
    return model, np.exp(np.clip(raw + off_pr, -10, 12))

# =========================================================
# Part 1: t+1 至 t+7 逐日提前期衰减曲线
# =========================================================
print("=== Part 1: 计算 t+1 至 t+7 逐日提前期衰减（2022–2023 测试集）===")
train_full = df[df["year"] <= 2021].copy()
test_df = df[df["year"] >= 2022].copy().reset_index(drop=True)
mask_ramp = test_df["phase"].values == "ramp_up"
mask_peak = test_df["phase"].values == "peak"

horizon_rows = []
for h in range(1, 8):
    tcol = f"target_h{h}"
    y_h = test_df[tcol].values
    p_base = test_df["cases_ma7"].values  # 过去 7 日日均作为逐日基线

    _, pred_a = fit_xgb(train_full, test_df, FEAT_A, tcol, CFG_XGB_A)
    _, pred_b = fit_xgb(train_full, test_df, FEAT_B, tcol, CFG_XGB_B)

    m_p  = calc_metrics(y_h, p_base)
    m_a  = calc_metrics(y_h, pred_a)
    m_b  = calc_metrics(y_h, pred_b)
    m_ra = calc_metrics(y_h[mask_ramp], pred_a[mask_ramp])
    m_rb = calc_metrics(y_h[mask_ramp], pred_b[mask_ramp])
    m_ka = calc_metrics(y_h[mask_peak], pred_a[mask_peak])
    m_kb = calc_metrics(y_h[mask_peak], pred_b[mask_peak])

    dm_all, p_all = dm_test_hac(test_df["date"], y_h, pred_a, pred_b, max_lag=max(h - 1, 1))
    horizon_rows.append({
        "Horizon": f"t+{h}",
        "Persist_WAPE": m_p["WAPE(%)"],
        "XGB_A_WAPE": m_a["WAPE(%)"],
        "XGB_B_WAPE": m_b["WAPE(%)"],
        "Delta_All": m_b["WAPE(%)"] - m_a["WAPE(%)"],
        "DM_p_All": p_all,
        "Ramp_A": m_ra["WAPE(%)"],
        "Ramp_B": m_rb["WAPE(%)"],
        "Peak_A": m_ka["WAPE(%)"],
        "Peak_B": m_kb["WAPE(%)"],
    })

h_df = pd.DataFrame(horizon_rows)
h_df.to_csv(rep_dir / "step9_horizon_h1_h7.csv", index=False)
print(h_df.round(3).to_string(index=False))

# =========================================================
# Part 2: 第 2 周窗口（t+8..t+14）扩展检验（自相关衰减后的气象增量）
# =========================================================
print("\n=== Part 2: 第 2 周窗口（t+8..t+14）气象特征增量检验 ===")
g = df.groupby("muni6")
df["target_w2_sum"] = g["target_7d_sum"].shift(-7)
df["date_diff_7"] = (g["date"].shift(-7) - df["date"]).dt.days
df["persist_7d"] = g["cases"].transform(lambda s: s.rolling(7, min_periods=7).sum())

w2_df = df[(df["date_diff_7"] == 7) & df["target_w2_sum"].notna()].copy()
tr_w2 = w2_df[w2_df["year"] <= 2021].copy()
te_w2 = w2_df[w2_df["year"] >= 2022].copy().reset_index(drop=True)
y_w2 = te_w2["target_w2_sum"].values

m_base_w2 = te_w2["phase"].values == "baseline"
m_ramp_w2 = te_w2["phase"].values == "ramp_up"
m_peak_w2 = te_w2["phase"].values == "peak"

w2_preds = {"Baseline_Persistence7d": te_w2["persist_7d"].values}
_, w2_preds["LGBM_ModelA"] = fit_lgbm(tr_w2, te_w2, FEAT_A, "target_w2_sum", CFG_LGBM)
_, w2_preds["LGBM_ModelB"] = fit_lgbm(tr_w2, te_w2, FEAT_B, "target_w2_sum", CFG_LGBM)
_, w2_preds["XGB_ModelA"]  = fit_xgb(tr_w2, te_w2, FEAT_A, "target_w2_sum", CFG_XGB_A)
xgb_w2_b, w2_preds["XGB_ModelB"] = fit_xgb(tr_w2, te_w2, FEAT_B, "target_w2_sum", CFG_XGB_B)

w2_rows = []
for name, p in w2_preds.items():
    w2_rows.append({
        "Model": name,
        "All_MAE": calc_metrics(y_w2, p)["MAE"],
        "All_WAPE(%)": calc_metrics(y_w2, p)["WAPE(%)"],
        "Base_WAPE(%)": calc_metrics(y_w2[m_base_w2], p[m_base_w2])["WAPE(%)"],
        "Ramp_WAPE(%)": calc_metrics(y_w2[m_ramp_w2], p[m_ramp_w2])["WAPE(%)"],
        "Peak_WAPE(%)": calc_metrics(y_w2[m_peak_w2], p[m_peak_w2])["WAPE(%)"],
    })
w2_res = pd.DataFrame(w2_rows)
w2_res.to_csv(rep_dir / "step9_week2_results.csv", index=False)
print(w2_res.round(2).to_string(index=False))

print("\n--- 第 2 周窗口 DM 显著性检验（HAC lag=13，DM>0 表示 Model B 更优）---")
dm_w2_rows = []
for fam in ["LGBM", "XGB"]:
    pa, pb = w2_preds[f"{fam}_ModelA"], w2_preds[f"{fam}_ModelB"]
    for scope, mask in [("All", np.ones(len(te_w2), dtype=bool)), ("Baseline", m_base_w2), ("Ramp_up", m_ramp_w2), ("Peak", m_peak_w2)]:
        stat, pval = dm_test_hac(te_w2.loc[mask, "date"], y_w2[mask], pa[mask], pb[mask], max_lag=13)
        wa = calc_metrics(y_w2[mask], pa[mask])["WAPE(%)"]
        wb = calc_metrics(y_w2[mask], pb[mask])["WAPE(%)"]
        dm_w2_rows.append({
            "Family": fam, "Scope": scope,
            "WAPE_A(%)": wa, "WAPE_B(%)": wb, "Delta_WAPE": wb - wa,
            "DM_stat": stat, "p_value": pval,
        })
dm_w2_df = pd.DataFrame(dm_w2_rows)
dm_w2_df.to_csv(rep_dir / "step9_week2_dm.csv", index=False)
print(dm_w2_df.round(4).to_string(index=False))

# =========================================================
# Part 3: 精确 TreeSHAP 解释（主模型 Week 1 XGB_ModelB + Week 2 对比）
# =========================================================
print("\n=== Part 3: 最优 XGB_ModelB 精确 TreeSHAP 可解释性分析 ===")
xgb_w1_b, _ = fit_xgb(train_full, test_df, FEAT_B, "target_7d_sum", CFG_XGB_B)

def compute_treeshap(model, X_df, feat_cols):
    dmat = xgb.DMatrix(X_df[feat_cols].values, feature_names=feat_cols)
    contribs = model.get_booster().predict(dmat, pred_contribs=True)
    return pd.DataFrame(contribs[:, :-1], columns=feat_cols)

shap_w1 = compute_treeshap(xgb_w1_b, test_df, FEAT_B)
shap_w2 = compute_treeshap(xgb_w2_b, te_w2, FEAT_B)

# 1. 全局 Top 15 特征（Week 1 主模型）
mean_abs_w1 = shap_w1.abs().mean().sort_values(ascending=False)
tot_w1 = mean_abs_w1.sum()
global_shap = pd.DataFrame({
    "Feature": mean_abs_w1.index,
    "MeanAbsSHAP_W1": mean_abs_w1.values,
    "Share_W1(%)": mean_abs_w1.values / tot_w1 * 100.0,
})
mean_abs_w2 = shap_w2.abs().mean()
tot_w2 = mean_abs_w2.sum()
global_shap["MeanAbsSHAP_W2"] = global_shap["Feature"].map(mean_abs_w2)
global_shap["Share_W2(%)"] = global_shap["MeanAbsSHAP_W2"] / tot_w2 * 100.0
global_shap.to_csv(rep_dir / "step9_shap_global.csv", index=False)

print("\n--- 1. 全局 Top 15 特征重要性（对数计数空间 Mean|SHAP|）---")
print(global_shap.head(15).round(4).to_string(index=False))

# 2. 按特征组统计（Week 1 全量 / 分期 vs Week 2 全量）
GROUPS = {
    "Endogenous_History": ENDO_HIST_COLS,
    "Calendar_Seasonality": CAL_COLS,
    "Weather_Short_1_7d": W_SHORT,
    "Weather_Mid_8_14d": W_MID,
    "Weather_Long_15_28d": W_LONG,
    "City_FixedEffects": city_dummy_cols,
}

def group_share(shap_df, mask=None):
    sub = shap_df if mask is None else shap_df.loc[mask]
    abs_sum = sub.abs().mean()
    total = abs_sum.sum()
    out = {gname: float(abs_sum[cols].sum() / total * 100.0) for gname, cols in GROUPS.items()}
    out["Weather_Total(%)"] = out["Weather_Short_1_7d"] + out["Weather_Mid_8_14d"] + out["Weather_Long_15_28d"]
    return out

phase_comp = pd.DataFrame([
    {"Scope": "Week1_All",      **group_share(shap_w1)},
    {"Scope": "Week1_Baseline", **group_share(shap_w1, test_df["phase"].values == "baseline")},
    {"Scope": "Week1_Ramp_up",  **group_share(shap_w1, test_df["phase"].values == "ramp_up")},
    {"Scope": "Week1_Peak",     **group_share(shap_w1, test_df["phase"].values == "peak")},
    {"Scope": "Week2_All",      **group_share(shap_w2)},
    {"Scope": "Week2_Ramp_up",  **group_share(shap_w2, te_w2["phase"].values == "ramp_up")},
    {"Scope": "Week2_Peak",     **group_share(shap_w2, te_w2["phase"].values == "peak")},
])
phase_comp.to_csv(rep_dir / "step9_shap_by_phase.csv", index=False)

print("\n--- 2. 特征组 SHAP 占比（%）：Week 1 分期 vs Week 2 对比 ---")
print(phase_comp.round(2).to_string(index=False))

# 3. 气象内部各变量（温/湿/雨）在 Week 1 与 Week 2 的占比排序
w_only = global_shap[global_shap["Feature"].isin(WEATHER_COLS)].sort_values("MeanAbsSHAP_W1", ascending=False)
print("\n--- 3. 多尺度气象特征内部贡献排序（Week 1 vs Week 2）---")
print(w_only.round(4).to_string(index=False))

# 保存 Week 1 测试集 SHAP 明细供 Figure 4 绘图（含原特征值与分期）
shap_save = pd.concat([
    test_df[["muni6", "city", "date", "phase"] + WEATHER_COLS + ["inc_roll7_mean", "inc_growth_7d"]].reset_index(drop=True),
    shap_w1.add_prefix("shap_").reset_index(drop=True),
], axis=1)
shap_save.to_parquet(proc_dir / "shap_xgb_modelB_test.parquet", index=False)
print("\n完成！SHAP 明细已保存至 data/processed/shap_xgb_modelB_test.parquet")
