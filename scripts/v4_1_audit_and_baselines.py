from pathlib import Path
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2026)

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def mae_fn(yt, yp):
    return float(np.mean(np.abs(yt - yp)))

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def paired_block_boot(df_eval, stat_fn, block_len=14, B=1000):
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

# =========================================================
# 1. 加载现有数据
# =========================================================
feat_df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
feat_df["muni6"] = feat_df["muni6"].astype(str)
feat_df = feat_df.sort_values(["muni6", "date"]).reset_index(drop=True)

m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet")
m_df["date"] = pd.to_datetime(m_df["date"])
m_df["muni6"] = m_df["muni6"].astype(str)

e56_df = pd.read_parquet(proc_dir / "v4_e5_e6_realtime_loco_predictions.parquet")
e56_df["date"] = pd.to_datetime(e56_df["date"])
e56_df["muni6"] = e56_df["muni6"].astype(str)

loco_df = pd.read_parquet(proc_dir / "v2_loco_predictions.parquet")
loco_df["date"] = pd.to_datetime(loco_df["date"])
loco_df["muni6"] = loco_df["muni6"].astype(str)

# =========================================================
# 实验 (1): 实时 7 天持续性基线 & 完整度/现报修正持续性基线
# =========================================================
print("=== [V4.1 Exp 1] 实时业务基线对照 (2022–2023 Holdout) ===")
fcols = list(feat_df.columns)

# 自动探测过去 7 天右截断病例列
rt7_col = next((c for c in fcols if any(k in c.lower() for k in ("rt_", "trunc_", "asof_")) and ("7d" in c.lower() or "sum_7" in c.lower() or "sum7" in c.lower()) and "nowcast" not in c.lower() and "ma" not in c.lower()), None)
if rt7_col is None:
    rt_day = next((c for c in fcols if any(k in c.lower() for k in ("rt_cases", "trunc_cases", "cases_rt", "rt_count")) and "lag" not in c.lower()), None)
    if rt_day is not None:
        feat_df["_rt_persist_7d"] = feat_df.groupby("muni6")[rt_day].transform(lambda s: s.rolling(7, min_periods=1).sum())
        rt7_col = "_rt_persist_7d"
    else:
        # 回退：找含 rt_ 且含 ma7 或 mean_7 的列乘 7
        rt_ma7 = next(c for c in fcols if any(k in c.lower() for k in ("rt_", "trunc_")) and ("ma7" in c.lower() or "mean7" in c.lower() or "mean_7" in c.lower()))
        feat_df["_rt_persist_7d"] = feat_df[rt_ma7] * 7.0
        rt7_col = "_rt_persist_7d"

# 自动探测过去 7 天现报/完整度修正病例列
nc7_col = next((c for c in fcols if "nowcast" in c.lower() and ("7d" in c.lower() or "sum_7" in c.lower() or "sum7" in c.lower()) and "lo" not in c.lower() and "hi" not in c.lower()), None)
if nc7_col is None:
    nc_day = next((c for c in fcols if "nowcast" in c.lower() and ("mean" in c.lower() or "cases" in c.lower()) and "7d" not in c.lower() and "14d" not in c.lower()), None)
    if nc_day is not None:
        feat_df["_nc_persist_7d"] = feat_df.groupby("muni6")[nc_day].transform(lambda s: s.rolling(7, min_periods=1).sum())
        nc7_col = "_nc_persist_7d"
    else:
        # 回退：用完整度列反推
        comp_col = next(c for c in fcols if "complete" in c.lower() and ("7" in c.lower() or "3" in c.lower()))
        feat_df["_nc_persist_7d"] = feat_df[rt7_col] / np.clip(feat_df[comp_col].values, 0.15, 1.0)
        nc7_col = "_nc_persist_7d"

print(f"  Detected columns -> RT Persistence: {rt7_col} | Adjusted Persistence: {nc7_col}")

base_df = m_df.merge(feat_df[["muni6", "date", rt7_col, nc7_col]], on=["muni6", "date"], how="inner").sort_values(["muni6", "date"]).reset_index(drop=True)
base_df["pred_RT_Persist"] = np.maximum(base_df[rt7_col].values.astype(float), 0.0)
base_df["pred_Adj_Persist"] = np.maximum(base_df[nc7_col].values.astype(float), 0.0)

b_rows = []
for name, col in [
    ("Real-Time 7-Day Persistence (Raw RT)", "pred_RT_Persist"),
    ("Completeness/Nowcast-Adjusted Persistence", "pred_Adj_Persist"),
    ("M1: Naive Deployment (Settled XGB)", "pred_M1_Naive_Deployment"),
    ("M3: Plug-in Bayes Nowcast + Settled XGB", "pred_M3_BayesNowcast_SettledXGB"),
    ("M2: Delay-Aware XGBoost", "pred_M2_DelayAware_XGB"),
]:
    yt, yp = base_df["target_7d_sum"].values, base_df[col].values
    w_o, w_l, w_h, _ = paired_block_boot(base_df, lambda d, c=col: wape_fn(d["target_7d_sum"].values, d[c].values))
    m_pk = base_df["phase"].values == "peak"
    b_rows.append({
        "Model": name,
        "MAE": round(mae_fn(yt, yp), 2),
        "Micro_WAPE(95%CI)": f"{w_o:.2f}% ({w_l:.2f}–{w_h:.2f})",
        "Bias": round(float(np.mean(yp - yt)), 2),
        "Peak_WAPE(%)": round(wape_fn(yt[m_pk], yp[m_pk]), 2),
    })

b_res = pd.DataFrame(b_rows)
b_res.to_csv(rep_dir / "v4_1_realtime_baselines.csv", index=False)
print(b_res.to_string(index=False))

for lbl, col in [("M2 - RT_Persist", "pred_RT_Persist"), ("M2 - Adj_Persist", "pred_Adj_Persist")]:
    dw, l, h, p = paired_block_boot(base_df, lambda d, c=col: wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values) - wape_fn(d["target_7d_sum"].values, d[c].values))
    print(f"  Paired Micro-WAPE Diff ({lbl}): {dw:+.2f} pp (95% CI: {l:+.2f} to {h:+.2f}, p_raw={p:.4f})")

# =========================================================
# 实验 (2): E5-Pois / E5-NB-Global / E5-NB-Local / E6-NB 对照
# =========================================================
print("\n=== [V4.1 Exp 2] E5/E6 跨城实时概率校准对照 (35-day Maturity Embargo) ===")

def run_local_conformal(df, pred_col, mode="nb_mom", embargo_d=35, win_len=90, eps=10.0):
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
                if mode == "poisson":
                    sig_j = np.sqrt(max(mu_all[j], eps))
                else:
                    ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
                    phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
                    sig_j = np.sqrt(mu_all[j] + phi * (mu_all[j] ** 2) + eps)
                s_buf.append(abs(y_all[j] - mu_all[j]) / sig_j)

            if mode == "poisson":
                sig_i = np.sqrt(max(mu_all[i], eps))
            else:
                ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
                phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
                sig_i = np.sqrt(mu_all[i] + phi * (mu_all[i] ** 2) + eps)
            rad = float(np.quantile(s_buf[-win_len:], 0.95)) * sig_i
            lo_arr[i] = max(mu_all[i] - rad, 0.0)
            hi_arr[i] = mu_all[i] + rad
    return lo_arr, hi_arr

def run_global_source_nb_conformal(df, target_pred_col, source_pred_col="pred_M2_DelayAware_XGB", embargo_d=35, win_len=90, eps=10.0):
    """严格零样本冷启动校准：仅使用其余 7 座源城市在 [t-124, t-35] 内的已成熟 M2 残差池估计 phi_t 和 q_t"""
    n = len(df)
    lo_arr, hi_arr = np.zeros(n), np.zeros(n)
    dates = df["date"].values
    munis = df["muni6"].values
    y_all = df["target_7d_sum"].values.astype(float)
    mu_src = np.maximum(df[source_pred_col].values.astype(float), 0.0)
    mu_tgt = np.maximum(df[target_pred_col].values.astype(float), 0.0)

    # 预建按 (muni6) 索引的数组以便快速切片
    unique_dates = np.sort(df["date"].unique())
    date_to_pos = {d: k for k, d in enumerate(unique_dates)}
    d_pos = np.array([date_to_pos[d] for d in dates])

    for target_muni in sorted(df["muni6"].unique()):
        tgt_idx = np.where(munis == target_muni)[0]
        src_mask = munis != target_muni

        for i in tgt_idx:
            t_p = d_pos[i]
            win_mask = src_mask & (d_pos <= t_p - embargo_d) & (d_pos >= t_p - embargo_d - win_len + 1)
            if np.sum(win_mask) >= 50:
                ym, mm = y_all[win_mask], mu_src[win_mask]
                phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0))
                scores = np.abs(ym - mm) / np.sqrt(mm + phi * (mm ** 2) + eps)
                qt = float(np.quantile(scores, 0.95))
            else:
                phi, qt = 0.05, 2.5
            rad = qt * np.sqrt(mu_tgt[i] + phi * (mu_tgt[i] ** 2) + eps)
            lo_arr[i] = max(mu_tgt[i] - rad, 0.0)
            hi_arr[i] = mu_tgt[i] + rad
    return lo_arr, hi_arr

def summarize_int(df, lo, hi, label):
    yt = df["target_7d_sum"].values
    m_rm = df["phase"].values == "ramp_up"
    m_pk = df["phase"].values == "peak"
    return {
        "Experiment": label,
        "All_Cov(%)": round(float(np.mean((yt >= lo) & (yt <= hi)) * 100.0), 2),
        "Ramp_Cov(%)": round(float(np.mean((yt[m_rm] >= lo[m_rm]) & (yt[m_rm] <= hi[m_rm])) * 100.0), 2),
        "Peak_Cov(%)": round(float(np.mean((yt[m_pk] >= lo[m_pk]) & (yt[m_pk] <= hi[m_pk])) * 100.0), 2),
        "Mean_Width": round(float(np.mean(hi - lo)), 2),
        "Median_Width": round(float(np.median(hi - lo)), 2),
        "Winkler_95": round(float(np.mean(winkler_vec(yt, lo, hi))), 2),
    }

e56_df = e56_df.sort_values(["muni6", "date"]).reset_index(drop=True)
lo_e5_p,   hi_e5_p   = run_local_conformal(e56_df, "pred_E5_M2_LOCO_ZS", mode="poisson", embargo_d=35)
lo_e5_nbg, hi_e5_nbg = run_global_source_nb_conformal(e56_df, "pred_E5_M2_LOCO_ZS", embargo_d=35)
lo_e5_nbl, hi_e5_nbl = run_local_conformal(e56_df, "pred_E5_M2_LOCO_ZS", mode="nb_mom",  embargo_d=35)
lo_e6_nb,  hi_e6_nb  = run_local_conformal(e56_df, "pred_E6_M2_LOCO_FS", mode="nb_mom",  embargo_d=35)

cal_ctrl = pd.DataFrame([
    summarize_int(e56_df, lo_e5_p,   hi_e5_p,   "E5-Pois: E5 + Local Rolling Pois (35d)"),
    summarize_int(e56_df, lo_e5_nbg, hi_e5_nbg, "E5-NB-Global: E5 + Source-City NB (True Zero-Shot)"),
    summarize_int(e56_df, lo_e5_nbl, hi_e5_nbl, "E5-NB-Local: E5 + Online Local NB (35d)"),
    summarize_int(e56_df, lo_e6_nb,  hi_e6_nb,  "E6-NB: E6 (1yr Few-Shot) + Local NB (35d)"),
])
cal_ctrl.to_csv(rep_dir / "v4_1_e5_e6_calibration_controls.csv", index=False)
print(cal_ctrl.to_string(index=False))

# =========================================================
# 实验 (3): 报告延迟 x 跨城迁移交互效应配对 95% CI
# =========================================================
print("\n=== [V4.1 Exp 3] 报告延迟 x 跨城迁移交互效应检验 ===")
inter_df = e56_df[["muni6", "date", "target_7d_sum", "pred_M2_DelayAware_XGB", "pred_E5_M2_LOCO_ZS"]].merge(
    loco_df[["muni6", "date", "pred_indomain", "pred_loco_zs"]], on=["muni6", "date"], how="inner"
).sort_values(["muni6", "date"]).reset_index(drop=True)

def interaction_stat(d):
    yt = d["target_7d_sum"].values
    gap_rt = wape_fn(yt, d["pred_E5_M2_LOCO_ZS"].values) - wape_fn(yt, d["pred_M2_DelayAware_XGB"].values)
    gap_st = wape_fn(yt, d["pred_loco_zs"].values) - wape_fn(yt, d["pred_indomain"].values)
    return gap_rt - gap_st

d_int, l_int, h_int, p_int = paired_block_boot(inter_df, interaction_stat, block_len=14, B=1000)
print(f"  Interaction Delta = (E5 - M2) - (LOCO_Settled - M0): {d_int:+.2f} pp (95% CI: {l_int:+.2f} to {h_int:+.2f}, p_raw={p_int:.4f})")

pd.DataFrame([{
    "Metric": "Interaction: (E5 - M2) - (LOCO_Settled - M0) Micro-WAPE (pp)",
    "Estimate": round(d_int, 2),
    "CI_Low": round(l_int, 2),
    "CI_High": round(h_int, 2),
    "p_raw": round(p_int, 4),
}]).to_csv(rep_dir / "v4_1_delay_spatial_interaction.csv", index=False)

print("\nV4.1 全部审计与基线补强实验完成！结果已保存至 outputs/reports/v4_1_*.csv")
