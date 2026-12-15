from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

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

def fit_poisson_xgb(tr_df, feat_cols, n_est=1200):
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

def pred_poisson_xgb(m, g_rate, df, feat_cols):
    off = np.log(df["population"].values * g_rate)
    return np.maximum(m.predict(df[feat_cols].values, base_margin=off), 0.0)

def fit_quantile_xgb(tr_df, feat_cols, alpha, n_est=800):
    # 在每十万人发病率空间拟合分位数，消除城市人口量级差异
    y_inc = tr_df["target_7d_sum"].values / tr_df["population"].values * 100000.0
    m = XGBRegressor(
        objective="reg:quantileerror", quantile_alpha=alpha,
        n_estimators=n_est, learning_rate=0.03, max_depth=5,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=15, reg_lambda=1.5,
        random_state=42, n_jobs=-1, tree_method="hist",
    )
    m.fit(tr_df[feat_cols].values, y_inc, verbose=False)
    return m

def eval_interval(y_true, lo, hi, med, mask_ramp, mask_peak, alpha=0.05):
    lo = np.maximum(lo, 0.0)
    hi = np.maximum(hi, lo)
    cov_vec = (y_true >= lo) & (y_true <= hi)
    width = hi - lo
    winkler = width + (2.0 / alpha) * np.maximum(lo - y_true, 0.0) + (2.0 / alpha) * np.maximum(y_true - hi, 0.0)
    # 简版 WIS（基于中位数与 95% 区间）
    wis = (0.5 * np.abs(y_true - med) + (alpha / 2.0) * winkler) / 1.5
    return {
        "All_Cov(%)": float(np.mean(cov_vec) * 100.0),
        "Ramp_Cov(%)": float(np.mean(cov_vec[mask_ramp]) * 100.0),
        "Peak_Cov(%)": float(np.mean(cov_vec[mask_peak]) * 100.0),
        "Mean_Width": float(np.mean(width)),
        "Median_Width": float(np.median(width)),
        "Winkler_95": float(np.mean(winkler)),
        "WIS": float(np.mean(wis)),
    }

print("=== [V2-Step 2] 加载数据并运行 2017–2021 滚动交叉验证校准 ===")
df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
df["date"] = pd.to_datetime(df["date"]).dt.normalize()
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)

city_dummy_cols = [c for c in df.columns if c.startswith("city_")]
FEAT_B = ENDO_HIST_COLS + CAL_COLS + WEATHER_COLS + city_dummy_cols

# 1. 收集 2017–2021 五折滚动验证集的非一致性得分（用于 U0 与 U2/U4 校准）
cv_scores_pois = []
cv_scores_cqr  = []

for val_yr in [2017, 2018, 2019, 2020, 2021]:
    tr_f = df[df["year"] < val_yr]
    va_f = df[df["year"] == val_yr]
    y_va = va_f["target_7d_sum"].values
    pop_va = va_f["population"].values
    y_va_inc = y_va / pop_va * 100000.0

    # Poisson 点预测得分（U0）
    mp, gr = fit_poisson_xgb(tr_f, FEAT_B, n_est=900)
    yp = pred_poisson_xgb(mp, gr, va_f, FEAT_B)
    s_pois = np.abs(y_va - yp) / np.sqrt(np.maximum(yp, 10.0))
    cv_scores_pois.append(s_pois)

    # 分位数模型得分（U2 CQR，发病率空间）
    mq_lo = fit_quantile_xgb(tr_f, FEAT_B, 0.025, n_est=700)
    mq_hi = fit_quantile_xgb(tr_f, FEAT_B, 0.975, n_est=700)
    q_lo_inc = np.maximum(mq_lo.predict(va_f[FEAT_B].values), 0.0)
    q_hi_inc = np.maximum(mq_hi.predict(va_f[FEAT_B].values), q_lo_inc)
    s_cqr = np.maximum(q_lo_inc - y_va_inc, y_va_inc - q_hi_inc)
    cv_scores_cqr.append(s_cqr)
    print(f"  Fold {val_yr} 校准完成 (n={len(va_f)})")

cal_pois = np.concatenate(cv_scores_pois)
cal_cqr  = np.concatenate(cv_scores_cqr)
q95_pois = float(np.quantile(cal_pois, 0.95))
q95_cqr  = float(np.quantile(cal_cqr, 0.95))

# 2. 在 2010–2021 全量数据上训练最终模型并在 2022–2023 测试集上评估 U0–U4
print("\n=== 训练 2010–2021 最终点预测与分位数模型并在 2022–2023 测试集评估 U0–U4 ===")
tr_all = df[df["year"] <= 2021]
te     = df[df["year"] >= 2022].sort_values(["muni6", "date"]).reset_index(drop=True)
y_te   = te["target_7d_sum"].values
pop_te = te["population"].values
scale  = pop_te / 100000.0

mask_ramp = te["phase"].values == "ramp_up"
mask_peak = te["phase"].values == "peak"

# 点预测（用于 U0、U3 与 WIS 中位数参考）
mp_fin, gr_fin = fit_poisson_xgb(tr_all, FEAT_B, n_est=1200)
y_hat_pois = pred_poisson_xgb(mp_fin, gr_fin, te, FEAT_B)

# 分位数预测（0.025 / 0.50 / 0.975，防止分位数交叉）
mq025 = fit_quantile_xgb(tr_all, FEAT_B, 0.025, n_est=800)
mq500 = fit_quantile_xgb(tr_all, FEAT_B, 0.500, n_est=800)
mq975 = fit_quantile_xgb(tr_all, FEAT_B, 0.975, n_est=800)

q025_inc = np.maximum(mq025.predict(te[FEAT_B].values), 0.0)
q500_inc = np.maximum(mq500.predict(te[FEAT_B].values), q025_inc)
q975_inc = np.maximum(mq975.predict(te[FEAT_B].values), q500_inc)

# U0: 原 V1 Poisson-scaled Split Conformal
u0_lo = np.maximum(y_hat_pois - q95_pois * np.sqrt(np.maximum(y_hat_pois, 10.0)), 0.0)
u0_hi = y_hat_pois + q95_pois * np.sqrt(np.maximum(y_hat_pois, 10.0))

# U1: 纯 XGBoost 分位数回归（未共形校准）
u1_lo = q025_inc * scale
u1_hi = q975_inc * scale
u1_md = q500_inc * scale

# U2: CQR（发病率空间共形化分位数回归）
u2_lo = np.maximum(q025_inc - q95_cqr, 0.0) * scale
u2_hi = (q975_inc + q95_cqr) * scale

# U3: 严格因果滚动窗口共形（Rolling-Window Conformal，90天窗口 + 7天目标隔离）
u3_lo = np.zeros(len(te))
u3_hi = np.zeros(len(te))
s_pois_te = np.abs(y_te - y_hat_pois) / np.sqrt(np.maximum(y_hat_pois, 10.0))

for muni6, idx in te.groupby("muni6").groups.items():
    idx = np.asarray(idx)
    hist_buf = list(cal_pois[-90:])  # 冷启动取 2021 年末残差
    for pos, i in enumerate(idx):
        # 严格 7 天隔离：仅当 t-7 的 7 天目标完全结算后才纳入窗口
        if pos >= 7:
            hist_buf.append(float(s_pois_te[idx[pos - 7]]))
        win = hist_buf[-90:]
        q_loc = float(np.quantile(win, 0.95))
        rad = q_loc * np.sqrt(max(y_hat_pois[i], 10.0))
        u3_lo[i] = max(y_hat_pois[i] - rad, 0.0)
        u3_hi[i] = y_hat_pois[i] + rad

# U4: 在线自适应共形推断（ACI on CQR，严格 7 天隔离）
u4_lo = np.zeros(len(te))
u4_hi = np.zeros(len(te))
y_te_inc = y_te / scale
s_cqr_te = np.maximum(q025_inc - y_te_inc, y_te_inc - q975_inc)

ALPHA_TARGET = 0.05
GAMMA = 0.025  # ACI 步长

for muni6, idx in te.groupby("muni6").groups.items():
    idx = np.asarray(idx)
    alpha_t = ALPHA_TARGET
    cov_hist = np.zeros(len(idx), dtype=float)
    score_pool = list(cal_cqr[-365:])  # 最近一年校准池 + 在线滚动追加

    for pos, i in enumerate(idx):
        if pos >= 7:
            # 用 7 天前已结算目标的实际漏覆盖误差更新 alpha_t
            err_prev = 1.0 - cov_hist[pos - 7]
            alpha_t = float(np.clip(alpha_t + GAMMA * (ALPHA_TARGET - err_prev), 0.005, 0.25))
            score_pool.append(float(s_cqr_te[idx[pos - 7]]))

        q_t = float(np.quantile(score_pool[-365:], 1.0 - alpha_t))
        lo_i = max(q025_inc[i] - q_t, 0.0) * scale[i]
        hi_i = (q975_inc[i] + q_t) * scale[i]
        u4_lo[i], u4_hi[i] = lo_i, hi_i
        cov_hist[pos] = 1.0 if (lo_i <= y_te[i] <= hi_i) else 0.0

# 汇总 U0–U4 评估指标
methods = [
    ("U0_Poisson_SplitConformal (V1)", u0_lo, u0_hi, y_hat_pois),
    ("U1_XGB_QuantileRegression",      u1_lo, u1_hi, u1_md),
    ("U2_CQR_IncidenceSpace",          u2_lo, u2_hi, u1_md),
    ("U3_RollingWindow_Conformal",     u3_lo, u3_hi, y_hat_pois),
    ("U4_AdaptiveConformal_ACI_CQR",   u4_lo, u4_hi, u1_md),
]

rows = []
for name, lo, hi, md in methods:
    res = eval_interval(y_te, lo, hi, md, mask_ramp, mask_peak)
    rows.append({"Method": name, **res})

res_df = pd.DataFrame(rows)
res_df.to_csv(rep_dir / "v2_u0_u4_uncertainty_results.csv", index=False)
print("\n=== U0–U4 预测区间性能对比（2022–2023 独立测试集）===")
print(res_df.round(2).to_string(index=False))

# 保存区间预测供后续绘图
out_u = te[["muni6", "city", "date", "phase", "target_7d_sum"]].copy()
out_u["y_hat_pois"] = y_hat_pois
out_u["u0_lo"], out_u["u0_hi"] = u0_lo, u0_hi
out_u["u2_lo"], out_u["u2_hi"] = u2_lo, u2_hi
out_u["u4_lo"], out_u["u4_hi"] = u4_lo, u4_hi
out_u.to_parquet(proc_dir / "v2_u0_u4_intervals.parquet", index=False)
print("\n完成！结果已保存至 outputs/reports/v2_u0_u4_uncertainty_results.csv")
