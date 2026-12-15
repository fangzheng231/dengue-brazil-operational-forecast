from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(proc_dir / "features_master_8cities.parquet")
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)

# 城市固定效应哑变量（控制城市固有基线差异）
city_dummies = pd.get_dummies(df["muni6"], prefix="city", dtype=float)
city_dummy_cols = list(city_dummies.columns)
df = pd.concat([df, city_dummies], axis=1)

ENDO_COLS = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
    "weekday", "month", "doy_sin", "doy_cos",
]
NONNEG_INC_COLS = {
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std",
}
WEATHER_COLS = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]

FEAT_A = ENDO_COLS + city_dummy_cols
FEAT_B = ENDO_COLS + WEATHER_COLS + city_dummy_cols
FEAT_B_LOCAL = ENDO_COLS + WEATHER_COLS

# =========================================================
# 评估指标与 HAC-调整 Diebold-Mariano 检验
# =========================================================
def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-8) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / (np.sum(np.abs(y_true)) + eps) * 100.0)
    yp = np.maximum(y_pred, eps)
    t1 = np.where(y_true > 0, y_true * np.log(np.maximum(y_true, eps) / yp), 0.0)
    pdev = float(2.0 * np.mean(t1 - (y_true - yp)))
    return {"MAE": mae, "RMSE": rmse, "WAPE(%)": wape, "PoissonDev": pdev}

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

# =========================================================
# 统一训练与预测封装（修复中心化 Offset 与 GLM 对数变换）
# =========================================================
def fit_predict_model(model_type: str, train_df: pd.DataFrame, pred_df: pd.DataFrame, feat_cols: list, params: dict = None):
    params = params or {}
    y_tr = train_df["target_7d_sum"].values
    pop_tr = train_df["population"].values
    pop_pr = pred_df["population"].values

    # 关键修复：中心化人口偏移项 = log(pop * global_train_rate)，数学完全等价于 log(pop)
    global_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * global_rate)
    off_pr = np.log(pop_pr * global_rate)

    if model_type == "glm_poisson":
        tr_x_df = train_df[feat_cols].copy()
        pr_x_df = pred_df[feat_cols].copy()
        for c in feat_cols:
            if c in NONNEG_INC_COLS:
                tr_x_df[c] = np.log1p(np.maximum(tr_x_df[c].values, 0.0))
                pr_x_df[c] = np.log1p(np.maximum(pr_x_df[c].values, 0.0))
        scaler = StandardScaler()
        X_tr_s = sm.add_constant(scaler.fit_transform(tr_x_df.values), has_constant="add")
        X_pr_s = sm.add_constant(scaler.transform(pr_x_df.values), has_constant="add")
        res = sm.GLM(y_tr, X_tr_s, family=sm.families.Poisson(), offset=off_tr).fit(maxiter=100)
        eta = np.clip(X_pr_s @ res.params + off_pr, -10, 12)
        return np.exp(eta)

    X_tr = train_df[feat_cols].values
    X_pr = pred_df[feat_cols].values

    if model_type == "rf":
        y_rate_tr = train_df["target_7d_rate_100k"].values
        model = RandomForestRegressor(
            n_estimators=params.get("n_estimators", 200),
            max_depth=params.get("max_depth", 12),
            min_samples_leaf=params.get("min_samples_leaf", 5),
            n_jobs=-1,
            random_state=42,
        )
        model.fit(X_tr, y_rate_tr)
        pred_rate = np.maximum(model.predict(X_pr), 0.0)
        return pred_rate * pop_pr / 100000.0

    elif model_type == "lgbm":
        model = LGBMRegressor(
            objective="poisson",
            poisson_max_delta_step=1.5,
            n_estimators=params.get("n_estimators", 400),
            learning_rate=params.get("learning_rate", 0.03),
            max_depth=params.get("max_depth", 6),
            num_leaves=params.get("num_leaves", 31),
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_samples=30,
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )
        model.fit(X_tr, y_tr, init_score=off_tr)
        raw_pred = model.predict(X_pr, raw_score=True)
        return np.exp(np.clip(raw_pred + off_pr, -10, 12))

    elif model_type == "xgb":
        model = XGBRegressor(
            objective="count:poisson",
            max_delta_step=1.5,
            n_estimators=params.get("n_estimators", 400),
            learning_rate=params.get("learning_rate", 0.03),
            max_depth=params.get("max_depth", 5),
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=10,
            random_state=42,
            n_jobs=-1,
            tree_method="hist",
        )
        model.fit(X_tr, y_tr, base_margin=off_tr, verbose=False)
        return np.maximum(model.predict(X_pr, base_margin=off_pr), 0.0)

    else:
        raise ValueError(f"Unknown model_type: {model_type}")

# =========================================================
# 1. 构造基线预测（2022–2023 独立测试集）
# =========================================================
df["baseline_persist_7d"] = df.groupby("muni6")["cases"].transform(lambda s: s.rolling(7, min_periods=7).sum())
df["baseline_seasonal_364"] = df.groupby("muni6")["target_7d_sum"].shift(364)

train_full = df[df["year"] <= 2021].copy()
test_df = df[df["year"] >= 2022].copy().reset_index(drop=True)
y_test = test_df["target_7d_sum"].values

preds_test = {
    "Baseline_SeasonalNaive": test_df["baseline_seasonal_364"].fillna(0).values,
    "Baseline_Persistence7d": test_df["baseline_persist_7d"].fillna(0).values,
}

# =========================================================
# 2. 2017–2021 多年滚动时间原点验证（调优 LGBM/XGB + 收集共形残差）
# =========================================================
ROLL_YEARS = [2017, 2018, 2019, 2020, 2021]

def rolling_cv_select(model_type: str, feat_cols: list, grid: list):
    best_cfg, best_wape = None, float("inf")
    best_oof = None
    for cfg in grid:
        oof_list = []
        for vy in ROLL_YEARS:
            tr = df[df["year"] < vy]
            va = df[df["year"] == vy]
            p = fit_predict_model(model_type, tr, va, feat_cols, cfg)
            oof_list.append(pd.DataFrame({
                "muni6": va["muni6"].values,
                "date": va["date"].values,
                "population": va["population"].values,
                "y_true": va["target_7d_sum"].values,
                "y_pred": p,
            }))
        oof_df = pd.concat(oof_list, ignore_index=True)
        w = calc_metrics(oof_df["y_true"], oof_df["y_pred"])["WAPE(%)"]
        if w < best_wape:
            best_wape = w
            best_cfg = cfg
            best_oof = oof_df
    return best_cfg, best_wape, best_oof

print("=== 开始 2017–2021 多年滚动时间原点验证与超参数调优 ===")
lgbm_grid = [
    {"max_depth": 4, "num_leaves": 15, "learning_rate": 0.03, "n_estimators": 350},
    {"max_depth": 6, "num_leaves": 31, "learning_rate": 0.03, "n_estimators": 400},
]
xgb_grid = [
    {"max_depth": 4, "learning_rate": 0.03, "n_estimators": 350},
    {"max_depth": 6, "learning_rate": 0.03, "n_estimators": 400},
]

best_lgbm_a, w_la, oof_lgbm_a = rolling_cv_select("lgbm", FEAT_A, lgbm_grid)
best_lgbm_b, w_lb, oof_lgbm_b = rolling_cv_select("lgbm", FEAT_B, lgbm_grid)
best_xgb_a,  w_xa, oof_xgb_a  = rolling_cv_select("xgb",  FEAT_A, xgb_grid)
best_xgb_b,  w_xb, oof_xgb_b  = rolling_cv_select("xgb",  FEAT_B, xgb_grid)

print(f"Rolling CV WAPE | LGBM-A: {w_la:.2f}% {best_lgbm_a} | LGBM-B: {w_lb:.2f}% {best_lgbm_b}")
print(f"Rolling CV WAPE | XGB-A : {w_xa:.2f}% {best_xgb_a} | XGB-B : {w_xb:.2f}% {best_xgb_b}")

# =========================================================
# 3. 2010–2021 全量训练并在 2022–2023 独立测试集评估
# =========================================================
print("\n=== 正在训练全量模型并在 2022–2023 独立测试集评估 ===")
preds_test["GLM_ModelA"]  = fit_predict_model("glm_poisson", train_full, test_df, FEAT_A)
preds_test["GLM_ModelB"]  = fit_predict_model("glm_poisson", train_full, test_df, FEAT_B)
preds_test["RF_ModelA"]   = fit_predict_model("rf",          train_full, test_df, FEAT_A)
preds_test["RF_ModelB"]   = fit_predict_model("rf",          train_full, test_df, FEAT_B)
preds_test["LGBM_ModelA"] = fit_predict_model("lgbm",        train_full, test_df, FEAT_A, best_lgbm_a)
preds_test["LGBM_ModelB"] = fit_predict_model("lgbm",        train_full, test_df, FEAT_B, best_lgbm_b)
preds_test["XGB_ModelA"]  = fit_predict_model("xgb",         train_full, test_df, FEAT_A, best_xgb_a)
preds_test["XGB_ModelB"]  = fit_predict_model("xgb",         train_full, test_df, FEAT_B, best_xgb_b)

# Local vs Global 架构对比（8 城各自独立训练 Model B）
for mtype, cfg, label in [
    ("lgbm", best_lgbm_b, "LGBM_ModelB_Local"),
    ("xgb",  best_xgb_b,  "XGB_ModelB_Local"),
]:
    local_preds = np.zeros(len(test_df), dtype=float)
    for city_code in test_df["muni6"].unique():
        tr_c = train_full[train_full["muni6"] == city_code]
        te_idx = test_df["muni6"] == city_code
        te_c = test_df.loc[te_idx]
        local_preds[te_idx] = fit_predict_model(mtype, tr_c, te_c, FEAT_B_LOCAL, cfg)
    preds_test[label] = local_preds

# =========================================================
# 4. 汇总 Table 2（总体 + 爬坡期 + 高峰期 + DM 检验）
# =========================================================
rows = []
phase_arr = test_df["phase"].values
mask_ramp = phase_arr == "ramp_up"
mask_peak = phase_arr == "peak"

for name, pred in preds_test.items():
    m_all  = calc_metrics(y_test, pred)
    m_ramp = calc_metrics(y_test[mask_ramp], pred[mask_ramp])
    m_peak = calc_metrics(y_test[mask_peak], pred[mask_peak])
    rows.append({
        "Model": name,
        "All_MAE": m_all["MAE"],
        "All_RMSE": m_all["RMSE"],
        "All_WAPE(%)": m_all["WAPE(%)"],
        "All_PDev": m_all["PoissonDev"],
        "Ramp_MAE": m_ramp["MAE"],
        "Ramp_WAPE(%)": m_ramp["WAPE(%)"],
        "Peak_MAE": m_peak["MAE"],
        "Peak_WAPE(%)": m_peak["WAPE(%)"],
    })

table2 = pd.DataFrame(rows)
table2.to_csv(rep_dir / "table2_main_results.csv", index=False)

print("\n=== 1. 论文 Table 2 核心评估结果（2022–2023 独立测试集）===")
print(table2.round(2).to_string(index=False))

# =========================================================
# 5. Model B vs Model A 的 DM 显著性检验（总体 / 爬坡期 / 高峰期）
# =========================================================
print("\n=== 2. Diebold-Mariano (HAC lag=6) 显著性检验（Model B vs Model A，DM>0 表示 B 更优）===")
dm_rows = []
for family in ["GLM", "RF", "LGBM", "XGB"]:
    pa = preds_test[f"{family}_ModelA"]
    pb = preds_test[f"{family}_ModelB"]
    for scope, mask in [("All", np.ones(len(test_df), dtype=bool)), ("Ramp_up", mask_ramp), ("Peak", mask_peak)]:
        stat, pval = dm_test_hac(test_df.loc[mask, "date"], y_test[mask], pa[mask], pb[mask], max_lag=6)
        w_a = calc_metrics(y_test[mask], pa[mask])["WAPE(%)"]
        w_b = calc_metrics(y_test[mask], pb[mask])["WAPE(%)"]
        dm_rows.append({
            "Family": family, "Scope": scope,
            "WAPE_A(%)": w_a, "WAPE_B(%)": w_b, "Delta_WAPE": w_b - w_a,
            "DM_stat": stat, "p_value": pval,
        })
dm_df = pd.DataFrame(dm_rows)
dm_df.to_csv(rep_dir / "table2_dm_tests.csv", index=False)
print(dm_df.round(4).to_string(index=False))

# =========================================================
# 6. 共形预测（Conformal Prediction）95% 区间评估（以最优 Model B 为例）
# =========================================================
best_family = "LGBM" if calc_metrics(y_test, preds_test["LGBM_ModelB"])["WAPE(%)"] <= calc_metrics(y_test, preds_test["XGB_ModelB"])["WAPE(%)"] else "XGB"
best_oof_b = oof_lgbm_b if best_family == "LGBM" else oof_xgb_b
best_pred_b = preds_test[f"{best_family}_ModelB"]

# 使用相对缩放共形分数（按预测值大小自适应宽度，改善高峰期覆盖率）
best_oof_b["norm_res"] = np.abs(best_oof_b["y_true"] - best_oof_b["y_pred"]) / np.sqrt(np.maximum(best_oof_b["y_pred"], 10.0))
q95_scale = float(best_oof_b["norm_res"].quantile(0.95))

half_width = q95_scale * np.sqrt(np.maximum(best_pred_b, 10.0))
pi_low = np.maximum(0.0, best_pred_b - half_width)
pi_high = best_pred_b + half_width

cov_all  = float(np.mean((y_test >= pi_low) & (y_test <= pi_high)) * 100.0)
cov_ramp = float(np.mean((y_test[mask_ramp] >= pi_low[mask_ramp]) & (y_test[mask_ramp] <= pi_high[mask_ramp])) * 100.0)
cov_peak = float(np.mean((y_test[mask_peak] >= pi_low[mask_peak]) & (y_test[mask_peak] <= pi_high[mask_peak])) * 100.0)
mean_w   = float(np.mean(pi_high - pi_low))

print(f"\n=== 3. 共形预测 95% 区间评估（最优模型: {best_family}_ModelB，泊松方差缩放）===")
print(f"总体覆盖率: {cov_all:.2f}% | 爬坡期覆盖率: {cov_ramp:.2f}% | 高峰期覆盖率: {cov_peak:.2f}% | 平均区间宽度: {mean_w:.1f} 例")

out_pred = test_df[["muni6", "city", "date", "population", "phase", "phase_q85", "target_7d_sum"]].copy()
for name, pred in preds_test.items():
    out_pred[f"pred_{name}"] = pred
out_pred["best_model"] = best_family
out_pred["pi95_low"] = pi_low
out_pred["pi95_high"] = pi_high
out_pred.to_parquet(proc_dir / "test_predictions_main.parquet", index=False)
print("\n完成！测试集预测明细已保存至 data/processed/test_predictions_main.parquet")
