from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2026)

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def paired_block_boot(df_eval, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_eval))
    city_blocks = [
        [np.asarray(idx)[i:i+block_len] for i in range(0, len(idx), block_len)]
        for _, idx in df_eval.groupby("muni6").groups.items()
    ]
    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = [blocks[k] for blocks in city_blocks for k in rng.integers(0, len(blocks), size=len(blocks))]
        vals[b] = float(stat_fn(df_eval.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_val = max(float(2.0 * min(np.mean(vals <= 0.0), np.mean(vals >= 0.0))), 1.0 / (B + 1.0))
    return obs, float(lo), float(hi), p_val

def run_local_conformal(df, pred_col, mode="nb_mom", embargo_d=35, win_len=90, eps=10.0):
    n = len(df)
    lo_arr, hi_arr = np.zeros(n), np.zeros(n)
    y_all = df["target_7d_sum"].values.astype(float)
    mu_all = np.maximum(df[pred_col].values.astype(float), 0.0)
    q_init = float(np.quantile(
        np.abs(y_all[:min(300, n)] - mu_all[:min(300, n)]) / np.sqrt(np.maximum(mu_all[:min(300, n)], eps)),
        0.95
    ))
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
    n = len(df)
    lo_arr, hi_arr = np.zeros(n), np.zeros(n)
    dates = df["date"].values
    munis = df["muni6"].values
    y_all = df["target_7d_sum"].values.astype(float)
    mu_src = np.maximum(df[source_pred_col].values.astype(float), 0.0)
    mu_tgt = np.maximum(df[target_pred_col].values.astype(float), 0.0)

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

def eval_early_warning(df, signal_col, label):
    thr = df["thresh_7d"].values
    y_true = (df["target_7d_sum"].values >= thr).astype(int)
    sig = df[signal_col].values.astype(float)
    y_pred = (sig >= thr).astype(int)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))

    sens = tp / (tp + fn + 1e-9) * 100.0
    prec = tp / (tp + fp + 1e-9) * 100.0
    far  = fp / (fp + tn + 1e-9) * 100.0
    auprc = float(average_precision_score(y_true, sig / (thr + 1e-9)))

    leads, missed = [], 0
    total_waves = 0
    for _, g in df.groupby("muni6", sort=True):
        g = g.sort_values("date").reset_index(drop=True)
        t_val = g["thresh_7d"].iloc[0]
        ob_idx = np.where(g["target_7d_sum"].values >= t_val)[0]
        if len(ob_idx) == 0:
            continue
        splits = np.where(np.diff(ob_idx) >= 14)[0] + 1
        for grp in np.split(ob_idx, splits):
            total_waves += 1
            s_idx, e_idx = int(grp[0]), int(grp[-1])
            onset_dt = g.loc[s_idx, "date"]
            w_start = max(0, s_idx - 14)
            hits = np.where(g.loc[w_start:e_idx, signal_col].values >= t_val)[0]
            if len(hits) == 0:
                missed += 1
            else:
                first_idx = w_start + int(hits[0])
                leads.append(float((onset_dt - g.loc[first_idx, "date"]).days))

    return {
        "Alert_Strategy": label,
        "Sensitivity(%)": round(sens, 2),
        "Precision(%)": round(prec, 2),
        "FAR(%)": round(far, 2),
        "AUPRC": round(auprc, 3),
        "Missed_Waves": f"{missed} / {total_waves}",
        "Median_Lead(d)": round(float(np.median(leads)), 1) if leads else np.nan,
        "Mean_Lead(d)": round(float(np.mean(leads)), 1) if leads else np.nan,
    }

# =========================================================
# 1. 加载与对齐数据
# =========================================================
feat_df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
feat_df["muni6"] = feat_df["muni6"].astype(str)
feat_df = feat_df.sort_values(["muni6", "date"]).reset_index(drop=True)

pop_col = next(c for c in feat_df.columns if c.lower() in ("pop", "population", "pop_est", "pop_2022"))
if "nowcast_7d_sum" in feat_df.columns:
    feat_df["pred_B1_AdjPersist"] = np.maximum(feat_df["nowcast_7d_sum"].values.astype(float), 0.0)
else:
    feat_df["pred_B1_AdjPersist"] = np.maximum(feat_df["nowcast_7d_inc"].values.astype(float) * feat_df[pop_col].values / 100000.0, 0.0)

if "cases_ma7" in feat_df.columns:
    ma7_col = "cases_ma7"
else:
    c_col = "cases" if "cases" in feat_df.columns else next(c for c in feat_df.columns if "case" in c.lower() and "rt_" not in c.lower())
    feat_df["_ma7"] = feat_df.groupby("muni6")[c_col].transform(lambda s: s.rolling(7, min_periods=1).mean())
    ma7_col = "_ma7"

hist_mask = (feat_df["date"] >= "2010-01-01") & (feat_df["date"] <= "2020-12-31")
q90_map = (feat_df.loc[hist_mask].groupby("muni6")[ma7_col].quantile(0.90) * 7.0).to_dict()

e56_df = pd.read_parquet(proc_dir / "v4_e5_e6_realtime_loco_predictions.parquet")
e56_df["date"] = pd.to_datetime(e56_df["date"])
e56_df["muni6"] = e56_df["muni6"].astype(str)

df = e56_df.merge(
    feat_df[["muni6", "date", "pred_B1_AdjPersist"]],
    on=["muni6", "date"], how="inner"
).sort_values(["muni6", "date"]).reset_index(drop=True)
df["thresh_7d"] = df["muni6"].map(q90_map)

# =========================================================
# 2. 计算各方案 35 天成熟期共形区间
# =========================================================
df["lo_b1_u3"],   df["hi_b1_u3"]   = run_local_conformal(df, "pred_B1_AdjPersist",    mode="poisson", embargo_d=35)
df["lo_b1_u7"],   df["hi_b1_u7"]   = run_local_conformal(df, "pred_B1_AdjPersist",    mode="nb_mom",  embargo_d=35)
df["lo_e3"],      df["hi_e3"]      = run_local_conformal(df, "pred_M2_DelayAware_XGB", mode="poisson", embargo_d=35)
df["lo_e3_nb"],   df["hi_e3_nb"]   = run_local_conformal(df, "pred_M2_DelayAware_XGB", mode="nb_mom",  embargo_d=35)
df["lo_e5_p"],    df["hi_e5_p"]    = run_local_conformal(df, "pred_E5_M2_LOCO_ZS",    mode="poisson", embargo_d=35)
df["lo_e5_nbg"],  df["hi_e5_nbg"]  = run_global_source_nb_conformal(df, "pred_E5_M2_LOCO_ZS", embargo_d=35)
df["lo_e5_nbl"],  df["hi_e5_nbl"]  = run_local_conformal(df, "pred_E5_M2_LOCO_ZS",    mode="nb_mom",  embargo_d=35)
df["lo_e6_nb"],   df["hi_e6_nb"]   = run_local_conformal(df, "pred_E6_M2_LOCO_FS",    mode="nb_mom",  embargo_d=35)

# =========================================================
# 3. 输出 Exp A: B1-U3 / B1-U7 vs E3 / E3-NB 区间校准表
# =========================================================
print("=== [V4.2 Exp A] 现报持续性基线 (B1) vs M2 概率校准对照 (35-day Embargo) ===")
int_df = pd.DataFrame([
    summarize_int(df, df["lo_b1_u3"].values, df["hi_b1_u3"].values, "B1-U3: Nowcast-Adj Persist + Pois (35d)"),
    summarize_int(df, df["lo_b1_u7"].values, df["hi_b1_u7"].values, "B1-U7: Nowcast-Adj Persist + NB-MoM (35d)"),
    summarize_int(df, df["lo_e3"].values,    df["hi_e3"].values,    "E3: M2 Delay-Aware + Pois (35d)"),
    summarize_int(df, df["lo_e3_nb"].values, df["hi_e3_nb"].values, "E3-NB: M2 Delay-Aware + NB-MoM (35d)"),
])
int_df.to_csv(rep_dir / "v4_2_b1_conformal_comparison.csv", index=False)
print(int_df.to_string(index=False))

# =========================================================
# 4. 输出 Exp B: B1 vs M2 暴发预警对照表
# =========================================================
print("\n=== [V4.2 Exp B] 现报持续性基线 (B1) vs M2 暴发预警对照 (11 Waves) ===")
ew_df = pd.DataFrame([
    eval_early_warning(df, "pred_B1_AdjPersist",     "B1 Point (Nowcast-Adj Persist)"),
    eval_early_warning(df, "hi_b1_u7",               "B1-U7 Upper Bound (35d NB-MoM)"),
    eval_early_warning(df, "pred_M2_DelayAware_XGB", "M2 Point (Tier 2 Surge)"),
    eval_early_warning(df, "hi_e3_nb",               "E3-NB Upper Bound (Tier 1 Prep)"),
])
ew_df.to_csv(rep_dir / "v4_2_b1_early_warning_comparison.csv", index=False)
print(ew_df.to_string(index=False))

# =========================================================
# 5. 输出 Exp C: 4 组核心配对 95% Block Bootstrap CI
# =========================================================
print("\n=== [V4.2 Exp C] 4 组关键概率校准对比的配对 95% Block Bootstrap CI (B=1,000) ===")

def diff_cov(d, lo1, hi1, lo2, hi2, phase=None):
    sub = d if phase is None else d[d["phase"] == phase]
    yt = sub["target_7d_sum"].values
    c1 = np.mean((yt >= sub[lo1].values) & (yt <= sub[hi1].values)) * 100.0
    c2 = np.mean((yt >= sub[lo2].values) & (yt <= sub[hi2].values)) * 100.0
    return float(c1 - c2)

def diff_wink(d, lo1, hi1, lo2, hi2):
    yt = d["target_7d_sum"].values
    w1 = np.mean(winkler_vec(yt, d[lo1].values, d[hi1].values))
    w2 = np.mean(winkler_vec(yt, d[lo2].values, d[hi2].values))
    return float(w1 - w2)

def diff_medw(d, lo1, hi1, lo2, hi2):
    m1 = np.median(d[hi1].values - d[lo1].values)
    m2 = np.median(d[hi2].values - d[lo2].values)
    return float(m1 - m2)

contrasts = [
    ("E5-NB-Global - E5-Pois",      "lo_e5_nbg", "hi_e5_nbg", "lo_e5_p",   "hi_e5_p"),
    ("E5-NB-Local - E5-NB-Global",  "lo_e5_nbl", "hi_e5_nbl", "lo_e5_nbg", "hi_e5_nbg"),
    ("E6-NB - E5-NB-Local",         "lo_e6_nb",  "hi_e6_nb",  "lo_e5_nbl", "hi_e5_nbl"),
    ("E3-NB - B1-U7",               "lo_e3_nb",  "hi_e3_nb",  "lo_b1_u7",  "hi_b1_u7"),
]

ci_rows = []
for name, lo1, hi1, lo2, hi2 in contrasts:
    for m_name, fn in [
        ("All_Cov (pp)",    lambda d, a=lo1, b=hi1, c=lo2, e=hi2: diff_cov(d, a, b, c, e, None)),
        ("Ramp_Cov (pp)",   lambda d, a=lo1, b=hi1, c=lo2, e=hi2: diff_cov(d, a, b, c, e, "ramp_up")),
        ("Peak_Cov (pp)",   lambda d, a=lo1, b=hi1, c=lo2, e=hi2: diff_cov(d, a, b, c, e, "peak")),
        ("Winkler_95",      lambda d, a=lo1, b=hi1, c=lo2, e=hi2: diff_wink(d, a, b, c, e)),
        ("Median_Width",    lambda d, a=lo1, b=hi1, c=lo2, e=hi2: diff_medw(d, a, b, c, e)),
    ]:
        est, lo, hi, p = paired_block_boot(df, fn, block_len=14, B=1000)
        ci_rows.append({
            "Contrast": name,
            "Metric": m_name,
            "Diff": round(est, 2),
            "95%_CI": f"{lo:+.2f} to {hi:+.2f}",
            "p_raw": round(p, 4),
        })

ci_df = pd.DataFrame(ci_rows)
ci_df.to_csv(rep_dir / "v4_2_paired_cis.csv", index=False)
print(ci_df.to_string(index=False))

print("\nV4.2 补强与配对 CI 计算全部完成！结果已保存至 outputs/reports/v4_2_*.csv")
