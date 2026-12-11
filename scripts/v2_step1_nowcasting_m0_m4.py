from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

in_dir   = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)

# 封版最优 XGBoost Model B 超参数（与 V1 严格对齐，确保公平对照）
CFG_XGB_B = {"max_depth": 5, "learning_rate": 0.03, "n_estimators": 1200}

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

def calc_metrics(y_true, y_pred, eps=1e-8):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.maximum(np.asarray(y_pred, dtype=float), 0.0)
    mae  = float(np.mean(np.abs(y_true - y_pred)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / (np.sum(np.abs(y_true)) + eps) * 100.0)
    bias = float(np.mean(y_pred - y_true))
    return {"MAE": mae, "WAPE(%)": wape, "Bias": bias}

def calc_macro_wape(df_eval, y_pred):
    tmp = pd.DataFrame({"muni6": df_eval["muni6"].values, "yt": df_eval["target_7d_sum"].values, "yp": np.maximum(y_pred, 0.0)})
    wapes = tmp.groupby("muni6").apply(lambda g: np.sum(np.abs(g["yt"] - g["yp"])) / (np.sum(np.abs(g["yt"])) + 1e-8) * 100.0)
    return float(wapes.mean())

def dm_test_hac(dates, y_true, pred_1, pred_2, max_lag=6):
    """DM > 0 表示 pred_2 优于 pred_1"""
    tmp = pd.DataFrame({
        "date": dates.values,
        "err1": np.abs(y_true - np.maximum(pred_1, 0.0)),
        "err2": np.abs(y_true - np.maximum(pred_2, 0.0)),
    })
    daily = tmp.groupby("date", sort=True)[["err1", "err2"]].mean()
    d = (daily["err1"] - daily["err2"]).values
    n = len(d)
    if n < 20:
        return np.nan, np.nan
    d_mean = np.mean(d)
    dc = d - d_mean
    var_hac = np.dot(dc, dc) / n
    for k in range(1, min(max_lag, n - 1) + 1):
        w = 1.0 - k / (max_lag + 1.0)
        var_hac += 2.0 * w * (np.dot(dc[k:], dc[:-k]) / n)
    if var_hac <= 0:
        return np.nan, np.nan
    dm_stat = d_mean / np.sqrt(var_hac / n)
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(dm_stat)))
    return float(dm_stat), float(p_val)

def fit_xgb(train_df, feat_cols, cfg):
    y_tr = train_df["target_7d_sum"].values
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
# 1. 读取数据与构建严格因果的日度上报矩阵 C[c, onset_day, lag]
# =========================================================
print("=== [V2-Step 1] 读取数据并重构 2010–2023 严格因果右截断与贝叶斯 Nowcasting ===")
df_ideal = pd.read_parquet(proc_dir / "features_master_8cities.parquet")
df_ideal["date"] = pd.to_datetime(df_ideal["date"]).dt.normalize()
df_ideal = df_ideal.sort_values(["muni6", "date"]).reset_index(drop=True)

city_dummies = pd.get_dummies(df_ideal["muni6"], prefix="city", dtype=float)
city_dummy_cols = list(city_dummies.columns)
df_ideal = pd.concat([df_ideal, city_dummies], axis=1)

events = pd.read_parquet(in_dir / "clean_confirmed_events_2010_2023.parquet")
events["onset_date"] = pd.to_datetime(events["onset_date"]).dt.normalize()
events["notif_date"] = pd.to_datetime(events["notif_date"]).dt.normalize()
events["lag_days"] = (events["notif_date"] - events["onset_date"]).dt.days

cities = sorted(df_ideal["muni6"].unique())
city_to_idx = {c: i for i, c in enumerate(cities)}
full_dates = pd.date_range("2010-01-01", "2023-12-31", freq="D")
n_days = len(full_dates)
start_date = full_dates[0]

c_idx = events["muni6"].map(city_to_idx).values
d_idx = (events["onset_date"] - start_date).dt.days.values
l_raw = events["lag_days"].values.astype(int)
valid = (d_idx >= 0) & (d_idx < n_days) & (l_raw >= 0)

# cnt_lag[c, s, k]：城市 c、发病日 s、报迟恰好 k 天 (k=0..28)；tot_cnt[c, s]：最终总确诊数
cnt_lag = np.zeros((len(cities), n_days, 29), dtype=np.float32)
tot_cnt = np.zeros((len(cities), n_days), dtype=np.float32)

v_c, v_d, v_l = c_idx[valid], d_idx[valid], l_raw[valid]
np.add.at(tot_cnt, (v_c, v_d), 1.0)
m28 = v_l <= 28
np.add.at(cnt_lag, (v_c[m28], v_d[m28], v_l[m28]), 1.0)
cum_cnt = np.cumsum(cnt_lag, axis=2)  # C[c, s, k]: s+k 日(含)前已上报累计

# 完整人口矩阵
panel_pop = pd.read_parquet(in_dir / "master_panel_8cities_2010_2023.parquet")[["muni6", "date", "population"]]
panel_pop["date"] = pd.to_datetime(panel_pop["date"]).dt.normalize()
pop_piv = panel_pop.pivot(index="date", columns="muni6", values="population").reindex(index=full_dates, columns=cities).values

# =========================================================
# 2. 滚动分层 Empirical-Bayes 完整度曲线 F_{i, m}(k)（零未来泄漏）
# =========================================================
# 按月滚动：在每个月第 1 天 m_start，仅用发病日 [m_start-365, m_start-29] 的完全可观测历史估计 F(k)
# 对 2010 年初冷启动，使用截至该日之前已满 29 天的历史（若不足则退回全局弱先验）
F_curve = np.zeros((len(cities), n_days, 29), dtype=np.float64)
months = pd.date_range("2010-01-01", "2023-12-31", freq="MS")

# 弱信息先验完整度（仅用于 2010-01 冷启动前 29 天）
prior_F_init = np.clip(np.linspace(0.15, 0.96, 29), 0.05, 0.99)
PRIOR_WEIGHT = 200.0  # Empirical Bayes 收缩权重（向 8 城全局滚动曲线收缩）

for mi, m_start in enumerate(months):
    m_end = months[mi + 1] if mi + 1 < len(months) else pd.Timestamp("2024-01-01")
    i_start = (m_start - start_date).days
    i_end   = min((m_end - start_date).days, n_days)

    # 历史窗口：[i_start - 365, i_start - 29]（严格在原点之前 >= 29 天）
    h_end = i_start - 29
    h_start = max(0, i_start - 365)

    if h_end <= h_start + 7:
        F_m = np.tile(prior_F_init, (len(cities), 1))
    else:
        # 8 城全局滚动完整度
        glob_tot = tot_cnt[:, h_start:h_end].sum()
        glob_cum = cum_cnt[:, h_start:h_end, :].sum(axis=(0, 1))
        if glob_tot > 20:
            F_glob = np.clip(glob_cum / glob_tot, 0.03, 0.995)
        else:
            F_glob = prior_F_init

        # 各城市 Empirical Bayes 收缩完整度
        F_m = np.empty((len(cities), 29), dtype=np.float64)
        for ci in range(len(cities)):
            c_tot = tot_cnt[ci, h_start:h_end].sum()
            c_cum = cum_cnt[ci, h_start:h_end, :].sum(axis=0)
            F_c = (c_cum + PRIOR_WEIGHT * F_glob) / (c_tot + PRIOR_WEIGHT)
            F_m[ci, :] = np.clip(np.maximum.accumulate(F_c), 0.03, 0.995)

    F_curve[:, i_start:i_end, :] = F_m[:, None, :]

# =========================================================
# 3. 逐日计算右截断特征 + Gamma-Poisson 贝叶斯 Nowcasting 特征
# =========================================================
rt_frames = []
t_range = np.arange(28, n_days)
ALPHA_PRIOR = 1.5  # 弱信息 Gamma 形状参数（防止低完整度处方差爆炸）

for ci, muni6 in enumerate(cities):
    obs_cnt = np.empty((len(t_range), 29), dtype=np.float64)
    F_mat   = np.empty((len(t_range), 29), dtype=np.float64)
    for k in range(29):
        obs_cnt[:, k] = cum_cnt[ci, t_range - k, k]
        F_mat[:, k]   = F_curve[ci, t_range, k]

    # 先验日均值 mu0：采用该原点 t 下滞后 14..28 天（已高度完整）的观测均值
    mu0 = np.maximum(obs_cnt[:, 14:29].mean(axis=1), 0.5)  # shape (T,)
    beta_prior = ALPHA_PRIOR / mu0[:, None]                # shape (T, 1)

    # 精确 Gamma-Poisson 后验期望与后验标准差
    post_rate = (ALPHA_PRIOR + obs_cnt) / (beta_prior + F_mat)
    unrep_mean = (1.0 - F_mat) * post_rate
    nc_mean = obs_cnt + unrep_mean
    nc_var  = unrep_mean * (1.0 + (1.0 - F_mat) / (beta_prior + F_mat))
    nc_sd   = np.sqrt(np.maximum(nc_var, 0.0))

    # 95% 后验可信区间（正态/Gamma 近似，截断于 obs_cnt 下界）
    nc_low  = np.maximum(obs_cnt, nc_mean - 1.96 * nc_sd)
    nc_high = nc_mean + 1.96 * nc_sd

    pop_vec = pop_piv[t_range, ci].astype(np.float64)
    obs_inc = obs_cnt / pop_vec[:, None] * 100000.0
    nc_inc  = nc_mean / pop_vec[:, None] * 100000.0

    # 原始右截断 7d 滚均与增长率
    rt_r7_now  = obs_inc[:, 0:7].mean(axis=1)
    rt_r7_prev = obs_inc[:, 7:14].mean(axis=1)

    # Nowcast 校正后 7d 滚均与增长率
    nc_r7_now  = nc_inc[:, 0:7].mean(axis=1)
    nc_r7_prev = nc_inc[:, 7:14].mean(axis=1)

    # 7日累计 Nowcast 均值、区间与相对不确定性
    nc_7d_sum = nc_mean[:, 0:7].sum(axis=1)
    nc_7d_sd  = np.sqrt(nc_var[:, 0:7].sum(axis=1))
    nc_7d_low = np.maximum(obs_cnt[:, 0:7].sum(axis=1), nc_7d_sum - 1.96 * nc_7d_sd)
    nc_7d_hi  = nc_7d_sum + 1.96 * nc_7d_sd

    rt_df_c = pd.DataFrame({
        "muni6": muni6,
        "date": full_dates[t_range],
        # 右截断原始内生特征（与 V1 严格同名）
        "rt_inc_lag_0": obs_inc[:, 0],
        "rt_inc_lag_1": obs_inc[:, 1],
        "rt_inc_lag_3": obs_inc[:, 3],
        "rt_inc_lag_7": obs_inc[:, 7],
        "rt_inc_lag_14": obs_inc[:, 14],
        "rt_inc_lag_21": obs_inc[:, 21],
        "rt_inc_lag_28": obs_inc[:, 28],
        "rt_inc_roll7_mean": rt_r7_now,
        "rt_inc_roll14_mean": obs_inc[:, 0:14].mean(axis=1),
        "rt_inc_roll28_mean": obs_inc[:, 0:28].mean(axis=1),
        "rt_inc_roll7_std": obs_inc[:, 0:7].std(axis=1, ddof=1),
        "rt_inc_growth_7d": (rt_r7_now - rt_r7_prev) / (rt_r7_prev + 0.1),
        # 贝叶斯 Nowcast 校正内生特征
        "nc_inc_lag_0": nc_inc[:, 0],
        "nc_inc_lag_1": nc_inc[:, 1],
        "nc_inc_lag_3": nc_inc[:, 3],
        "nc_inc_lag_7": nc_inc[:, 7],
        "nc_inc_lag_14": nc_inc[:, 14],
        "nc_inc_lag_21": nc_inc[:, 21],
        "nc_inc_lag_28": nc_inc[:, 28],
        "nc_inc_roll7_mean": nc_r7_now,
        "nc_inc_roll14_mean": nc_inc[:, 0:14].mean(axis=1),
        "nc_inc_roll28_mean": nc_inc[:, 0:28].mean(axis=1),
        "nc_inc_roll7_std": nc_inc[:, 0:7].std(axis=1, ddof=1),
        "nc_inc_growth_7d": (nc_r7_now - nc_r7_prev) / (nc_r7_prev + 0.1),
        # 显式概率 Nowcasting 元特征（供 M4 使用）
        "nowcast_7d_inc": nc_7d_sum / pop_vec * 100000.0,
        "nowcast_7d_low_inc": nc_7d_low / pop_vec * 100000.0,
        "nowcast_7d_hi_inc": nc_7d_hi / pop_vec * 100000.0,
        "completeness_0d": F_mat[:, 0],
        "completeness_3d": F_mat[:, 3],
        "completeness_7d": F_mat[:, 7],
        "delay_uncertainty": nc_7d_sd / (nc_7d_sum + 1.0),
        "nc_7d_sum_cases": nc_7d_sum,
        "rt_7d_sum_cases": obs_cnt[:, 0:7].sum(axis=1),
    })
    rt_frames.append(rt_df_c)

nc_feats = pd.concat(rt_frames, ignore_index=True)
df_all = df_ideal.merge(nc_feats, on=["muni6", "date"], how="inner")
assert len(df_all) == len(df_ideal)

# 保存供后续模块复用
df_all.to_parquet(proc_dir / "features_v2_nowcast.parquet", index=False)

# 检验独立 Nowcasting 对过去 7 天真实病例的现报还原精度（2022–2023）
te_mask = df_all["year"] >= 2022
obs_settled_7d = df_all.groupby("muni6")["cases"].transform(lambda s: s.rolling(7, min_periods=7).sum())
m_rt_now = calc_metrics(obs_settled_7d[te_mask], df_all.loc[te_mask, "rt_7d_sum_cases"])
m_nc_now = calc_metrics(obs_settled_7d[te_mask], df_all.loc[te_mask, "nc_7d_sum_cases"])
print(f"\n[现报校正质量核验 | 2022–2023 过去7日真实病例还原]")
print(f"  原始右截断观测 WAPE = {m_rt_now['WAPE(%)']:.2f}% (Bias = {m_rt_now['Bias']:+.1f})")
print(f"  贝叶斯 Nowcast WAPE = {m_nc_now['WAPE(%)']:.2f}% (Bias = {m_nc_now['Bias']:+.1f})")

# =========================================================
# 4. 运行 M0–M4 五组严格对照实验（2022–2023 独立测试集）
# =========================================================
print("\n=== 运行 M0–M4 五组报告延迟对照实验（XGBoost Model B）===")
FEAT_IDEAL = ENDO_HIST_COLS + CAL_COLS + WEATHER_COLS + city_dummy_cols
FEAT_RT    = [f"rt_{c}" for c in ENDO_HIST_COLS] + CAL_COLS + WEATHER_COLS + city_dummy_cols
FEAT_NC    = [f"nc_{c}" for c in ENDO_HIST_COLS] + CAL_COLS + WEATHER_COLS + city_dummy_cols
NC_META    = ["nowcast_7d_inc", "nowcast_7d_low_inc", "nowcast_7d_hi_inc",
              "completeness_0d", "completeness_3d", "completeness_7d", "delay_uncertainty"]
FEAT_M4    = FEAT_RT + [f"nc_{c}" for c in ENDO_HIST_COLS] + NC_META

tr = df_all[df_all["year"] <= 2021]
te = df_all[df_all["year"] >= 2022].reset_index(drop=True)
y_te = te["target_7d_sum"].values

mask_base = te["phase"].values == "baseline"
mask_ramp = te["phase"].values == "ramp_up"
mask_peak = te["phase"].values == "peak"

# 训练三个模型：Settled(用于 M0/M1/M3)、DelayAware-RT(用于 M2)、Nowcast+DelayAware(用于 M4)
m_settled, r_s = fit_xgb(tr, FEAT_IDEAL, CFG_XGB_B)
m_m2,      r_2 = fit_xgb(tr, FEAT_RT,    CFG_XGB_B)
m_m4,      r_4 = fit_xgb(tr, FEAT_M4,    CFG_XGB_B)

# M1 与 M3 使用与 m_settled 相同的特征列顺序（仅替换测试输入为右截断或 Nowcast 校正值）
te_m1_in = te.copy()
te_m3_in = te.copy()
for c in ENDO_HIST_COLS:
    te_m1_in[c] = te[f"rt_{c}"]
    te_m3_in[c] = te[f"nc_{c}"]

preds = {
    "M0_Ideal_Settled":               predict_xgb(m_settled, r_s, te,       FEAT_IDEAL),
    "M1_Naive_Deployment":            predict_xgb(m_settled, r_s, te_m1_in, FEAT_IDEAL),
    "M2_DelayAware_XGB":              predict_xgb(m_m2,      r_2, te,       FEAT_RT),
    "M3_BayesNowcast_SettledXGB":     predict_xgb(m_settled, r_s, te_m3_in, FEAT_IDEAL),
    "M4_BayesNowcast_DelayAwareXGB":  predict_xgb(m_m4,      r_4, te,       FEAT_M4),
}

rows = []
for name, p in preds.items():
    ma = calc_metrics(y_te, p)
    mb = calc_metrics(y_te[mask_base], p[mask_base])
    mr = calc_metrics(y_te[mask_ramp], p[mask_ramp])
    mp = calc_metrics(y_te[mask_peak], p[mask_peak])
    rows.append({
        "Model": name,
        "All_MAE": ma["MAE"], "All_WAPE(%)": ma["WAPE(%)"],
        "Macro_WAPE(%)": calc_macro_wape(te, p), "All_Bias": ma["Bias"],
        "Base_WAPE(%)": mb["WAPE(%)"], "Ramp_WAPE(%)": mr["WAPE(%)"], "Peak_WAPE(%)": mp["WAPE(%)"],
    })
res_df = pd.DataFrame(rows)
res_df.to_csv(rep_dir / "v2_m0_m4_results.csv", index=False)
print(res_df.round(2).to_string(index=False))

print("\n--- 核心 DM 显著性检验（HAC lag=6，DM>0 表示后者更优）---")
dm_pairs = [
    ("M3 vs M1 (独立Nowcast价值)",     "M1_Naive_Deployment",        "M3_BayesNowcast_SettledXGB"),
    ("M4 vs M2 (主预设：组合vs原V1)",  "M2_DelayAware_XGB",          "M4_BayesNowcast_DelayAwareXGB"),
    ("M4 vs M3 (组合vs独立Nowcast)",   "M3_BayesNowcast_SettledXGB", "M4_BayesNowcast_DelayAwareXGB"),
]
dm_rows = []
for lbl, k1, k2 in dm_pairs:
    for sc, mk in [("All", np.ones(len(te), dtype=bool)), ("Ramp_up", mask_ramp), ("Peak", mask_peak)]:
        st, pv = dm_test_hac(te.loc[mk, "date"], y_te[mk], preds[k1][mk], preds[k2][mk], max_lag=6)
        w1 = calc_metrics(y_te[mk], preds[k1][mk])["WAPE(%)"]
        w2 = calc_metrics(y_te[mk], preds[k2][mk])["WAPE(%)"]
        dm_rows.append({"Comparison": lbl, "Scope": sc, "WAPE_1": w1, "WAPE_2": w2, "Delta": w2 - w1, "DM": st, "p_value": pv})
dm_df = pd.DataFrame(dm_rows)
dm_df.to_csv(rep_dir / "v2_m0_m4_dm_tests.csv", index=False)
print(dm_df.round(4).to_string(index=False))

# 保存预测结果供后续模块与绘图使用
out_p = te[["muni6", "city", "date", "phase", "target_7d_sum"]].copy()
for k, v in preds.items():
    out_p[f"pred_{k}"] = v
out_p.to_parquet(proc_dir / "v2_m0_m4_predictions.parquet", index=False)
print("\n完成！V2-Step 1 结果已保存至 outputs/reports/v2_m0_m4_*.csv")
