from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.preprocessing import SplineTransformer
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

in_dir   = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

ENDO_HIST_COLS = [
    "inc_lag_0", "inc_lag_1", "inc_lag_3", "inc_lag_7", "inc_lag_14", "inc_lag_21", "inc_lag_28",
    "inc_roll7_mean", "inc_roll14_mean", "inc_roll28_mean", "inc_roll7_std", "inc_growth_7d",
]
CAL_COLS = ["weekday", "month", "doy_sin", "doy_cos"]
WEATHER_ORIG = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]

def calc_wape_mae(y_true, y_pred):
    yt = np.asarray(y_true, dtype=float)
    yp = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    wape = float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)
    mae  = float(np.mean(np.abs(yt - yp)))
    return wape, mae

def fit_pred_xgb(tr_df, te_df, feat_cols, n_est=1200):
    y_tr = tr_df["target_7d_sum"].values
    pop_tr = tr_df["population"].values
    g_rate = max(float(np.sum(y_tr) / np.sum(pop_tr)), 1e-9)
    off_tr = np.log(pop_tr * g_rate)
    off_te = np.log(te_df["population"].values * g_rate)
    m = XGBRegressor(
        objective="count:poisson", max_delta_step=1.5,
        n_estimators=n_est, learning_rate=0.03, max_depth=5,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=10, reg_lambda=1.0,
        random_state=42, n_jobs=-1, tree_method="hist",
    )
    m.fit(tr_df[feat_cols].values, y_tr, base_margin=off_tr, verbose=False)
    return np.maximum(m.predict(te_df[feat_cols].values, base_margin=off_te), 0.0)

# =========================================================
# 1. 构建严格无泄漏的 DLNM 暴露-滞后交叉基特征（1–28天）
# =========================================================
print("=== [V2-Step 4] 构建 DLNM 暴露-滞后交叉基特征 (1–28 d) ===")
panel = pd.read_parquet(in_dir / "master_panel_8cities_2010_2023.parquet")
panel["date"] = pd.to_datetime(panel["date"]).dt.normalize()
panel = panel.sort_values(["muni6", "date"]).reset_index(drop=True)
panel["log_precip"] = np.log1p(np.maximum(panel["precipitation"].values, 0.0))

# 滞后维度样条基 C(l): l = 0..27 (3 个基函数，平滑捕捉短期/中期/长期滞后权重)
lags = np.arange(28).reshape(-1, 1)
lag_spline = SplineTransformer(n_knots=3, degree=2, include_bias=False)
C_lag = lag_spline.fit_transform(lags)  # shape (28, 3)

# 暴露维度样条基 B(x): 严格仅在 2010–2021 训练集拟合节点，避免测试集泄漏
tr_panel_mask = panel["date"].dt.year <= 2021
dlnm_vars = [("tmean", "dlnm_t"), ("humidity", "dlnm_h"), ("log_precip", "dlnm_p")]

dlnm_frames = []
for muni6, g in panel.groupby("muni6", sort=True):
    g = g.sort_values("date").reset_index(drop=True)
    feat_dict = {"muni6": muni6, "date": g["date"].values}
    for col, prefix in dlnm_vars:
        # 全局 2010–2021 暴露样条
        sp_exp = SplineTransformer(n_knots=3, degree=2, include_bias=False)
        sp_exp.fit(panel.loc[tr_panel_mask, [col]].values)
        B_exp = sp_exp.transform(g[[col]].values)  # shape (T, 3)
        n_b = B_exp.shape[1]
        n_c = C_lag.shape[1]
        # 交叉基张量卷积：对每个 t >= 27 计算 sum_{l=0}^{27} B(x_{t-l}) * C(l)
        T = len(g)
        for bi in range(n_b):
            for ci in range(n_c):
                # 使用 np.convolve 实现严格因果卷积
                w_lag = C_lag[:, ci]
                conv = np.convolve(B_exp[:, bi], w_lag, mode="full")[:T]
                conv[:27] = np.nan
                feat_dict[f"{prefix}_b{bi}_l{ci}"] = conv
    dlnm_frames.append(pd.DataFrame(feat_dict))

dlnm_df = pd.concat(dlnm_frames, ignore_index=True)

df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
df["date"] = pd.to_datetime(df["date"]).dt.normalize()
df = df.merge(dlnm_df, on=["muni6", "date"], how="inner")

# 增加关键气象交互项
df["inter_t_h_w1_7"]   = df["tmean_w1_7"] * df["humidity_w1_7"]
df["inter_t_p_w15_28"] = df["tmean_w15_28"] * np.log1p(np.maximum(df["precip_sum_w15_28"], 0.0))

city_dummy_cols = [c for c in df.columns if c.startswith("city_")]
BASE_FEAT = ENDO_HIST_COLS + CAL_COLS + city_dummy_cols

dlnm_t_cols = [c for c in df.columns if c.startswith("dlnm_t_")]
dlnm_h_cols = [c for c in df.columns if c.startswith("dlnm_h_")]
dlnm_p_cols = [c for c in df.columns if c.startswith("dlnm_p_")]
INTER_COLS  = ["inter_t_h_w1_7", "inter_t_p_w15_28"]

# =========================================================
# 2. 运行 W0–W5 气象消融实验（2022–2023 独立测试集）
# =========================================================
print("=== 运行 W0–W5 多尺度与 DLNM 气象消融实验 ===")
tr = df[df["year"] <= 2021]
te = df[df["year"] >= 2022].reset_index(drop=True)
y_te = te["target_7d_sum"].values
mask_ramp = te["phase"].values == "ramp_up"
mask_peak = te["phase"].values == "peak"

w_configs = [
    ("W0_NoWeather (Model A)",          BASE_FEAT),
    ("W1_Orig14_MultiScale (Model B)",  BASE_FEAT + WEATHER_ORIG),
    ("W2_DLNM_Temp",                    BASE_FEAT + dlnm_t_cols),
    ("W3_DLNM_Temp_Humid",              BASE_FEAT + dlnm_t_cols + dlnm_h_cols),
    ("W4_DLNM_Temp_Humid_Precip",       BASE_FEAT + dlnm_t_cols + dlnm_h_cols + dlnm_p_cols),
    ("W5_Orig14_DLNM_Interactions",     BASE_FEAT + WEATHER_ORIG + dlnm_t_cols + dlnm_h_cols + dlnm_p_cols + INTER_COLS),
]

w_rows = []
w_preds = {}
for name, cols in w_configs:
    yp = fit_pred_xgb(tr, te, cols)
    w_preds[name] = yp
    w_all, m_all = calc_wape_mae(y_te, yp)
    w_rmp, _     = calc_wape_mae(y_te[mask_ramp], yp[mask_ramp])
    w_pk,  _     = calc_wape_mae(y_te[mask_peak], yp[mask_peak])
    # Macro-WAPE
    tmp = pd.DataFrame({"m": te["muni6"], "yt": y_te, "yp": yp})
    mw = float(tmp.groupby("m").apply(lambda g: np.sum(np.abs(g["yt"] - g["yp"])) / (np.sum(np.abs(g["yt"])) + 1e-8) * 100.0).mean())
    w_rows.append({
        "Config": name, "All_MAE": m_all, "All_WAPE(%)": w_all,
        "Macro_WAPE(%)": mw, "Ramp_WAPE(%)": w_rmp, "Peak_WAPE(%)": w_pk,
    })

w_df = pd.DataFrame(w_rows)
w_df.to_csv(rep_dir / "v2_w0_w5_dlnm_results.csv", index=False)
print(w_df.round(2).to_string(index=False))

# =========================================================
# 3. 模块 5：城市分层 Block Bootstrap (14天块, 1000次) + Holm 校正
# =========================================================
print("\n=== [模块 5] 城市分层 Block Bootstrap (14天块, B=1000) 与 Holm 多重检验校正 ===")
rng = np.random.default_rng(42)

def block_bootstrap_diff(df_eval, loss1, loss2, block_len=14, B=1000):
    """计算 loss2 - loss1 的均值差、95% CI 与双侧 p 值（负值表示模型2误差更低）"""
    diff = np.asarray(loss2, dtype=float) - np.asarray(loss1, dtype=float)
    obs_diff = float(np.mean(diff))
    # 按城市切分 14 天不重叠块
    city_blocks = []
    for _, idx in df_eval.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        blocks = [diff[idx[i:i+block_len]] for i in range(0, len(idx), block_len)]
        city_blocks.append(blocks)

    boot_means = np.empty(B, dtype=float)
    for b in range(B):
        vals = []
        for blocks in city_blocks:
            n_b = len(blocks)
            pick = rng.integers(0, n_b, size=n_b)
            vals.extend([blocks[k] for k in pick])
        boot_means[b] = float(np.mean(np.concatenate(vals)))

    ci_lo, ci_hi = np.percentile(boot_means, [2.5, 97.5])
    # 双侧检验 p 值
    p_val = float(2.0 * min(np.mean(boot_means <= 0.0), np.mean(boot_means >= 0.0)))
    p_val = max(p_val, 1.0 / (B + 1.0))
    return obs_diff, float(ci_lo), float(ci_hi), p_val

# 加载前面各模块的预测结果做统一校验
p_m = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
p_u = pd.read_parquet(proc_dir / "v2_u0_u4_intervals.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
p_l = pd.read_parquet(proc_dir / "v2_loco_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)

# 构造各对比的逐日损失向量
yt_m = p_m["target_7d_sum"].values
loss_m1 = np.abs(yt_m - p_m["pred_M1_Naive_Deployment"].values)
loss_m2 = np.abs(yt_m - p_m["pred_M2_DelayAware_XGB"].values)
loss_m3 = np.abs(yt_m - p_m["pred_M3_BayesNowcast_SettledXGB"].values)
loss_m4 = np.abs(yt_m - p_m["pred_M4_BayesNowcast_DelayAwareXGB"].values)

# U3 vs U0 Winkler Score 逐日损失
def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

yt_u = p_u["target_7d_sum"].values
w_u0 = winkler_vec(yt_u, p_u["u0_lo"].values, p_u["u0_hi"].values)
w_u3 = winkler_vec(yt_u, p_u["u3_lo"].values, p_u["u3_hi"].values) if "u3_lo" in p_u.columns else None

# LOCO Zero-Shot vs Persistence
yt_l = p_l["target_7d_sum"].values
loss_loco_zs = np.abs(yt_l - p_l["pred_loco_zs"].values)
te_sorted = te.sort_values(["muni6", "date"]).reset_index(drop=True)
p_ps_vec = te_sorted["inc_roll7_mean"].values * 7.0 * te_sorted["population"].values / 100000.0
loss_ps = np.abs(te_sorted["target_7d_sum"].values - p_ps_vec)

# 最优 DLNM vs W0
best_w_name = w_df.sort_values("All_WAPE(%)").iloc[0]["Config"]
loss_w0 = np.abs(y_te - w_preds["W0_NoWeather (Model A)"])
loss_wb = np.abs(y_te - w_preds[best_w_name])

boot_specs = [
    ("M3 (Nowcast) vs M1 (Naive) [MAE]",         p_m, loss_m1, loss_m3),
    ("M4 (Combo) vs M3 (Nowcast) [MAE]",         p_m, loss_m3, loss_m4),
    ("M4 (Combo) vs M2 (DelayAware) [MAE]",      p_m, loss_m2, loss_m4),
    ("LOCO Zero-Shot vs Persistence [MAE]",      te_sorted, loss_ps, loss_loco_zs),
    (f"{best_w_name} vs W0 (NoWeather) [MAE]",   te,  loss_w0, loss_wb),
]

b_rows = []
for lbl, dfe, l1, l2 in boot_specs:
    d_obs, ci_l, ci_h, pv = block_bootstrap_diff(dfe, l1, l2, block_len=14, B=1000)
    b_rows.append({"Comparison": lbl, "Diff(M2-M1)": d_obs, "CI_95_Low": ci_l, "CI_95_High": ci_h, "p_raw": pv})

b_df = pd.DataFrame(b_rows)
# Holm-Bonferroni 多重检验校正
order = np.argsort(b_df["p_raw"].values)
m_tests = len(b_df)
p_holm = np.empty(m_tests)
running_max = 0.0
for rank, idx in enumerate(order):
    adj = min(1.0, b_df["p_raw"].values[idx] * (m_tests - rank))
    running_max = max(running_max, adj)
    p_holm[idx] = running_max
b_df["p_holm"] = p_holm
b_df.to_csv(rep_dir / "v2_block_bootstrap_holm.csv", index=False)
print(b_df.round(4).to_string(index=False))
print("\n全部 V2 五大模块实验已圆满完成！所有结果均保存在 outputs/reports/ 下。")
