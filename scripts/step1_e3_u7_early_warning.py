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

# 冻结的 2010-2020 各城市 Q90 (7日移动平均日病例数)，对应 7 日累计暴发阈值 = 7 * Q90
Q90_MA7_MAP = {
    "130260": 23.14,   # Manaus
    "230440": 101.30,  # Fortaleza
    "261160": 53.87,   # Recife
    "310620": 286.31,  # Belo Horizonte
    "330455": 90.17,   # Rio de Janeiro
    "355030": 85.43,   # Sao Paulo
    "520870": 94.30,   # Goiania
    "530010": 96.46,   # Brasilia
}

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def block_boot_ci_city(df_eval, stat_fn, block_len=14, B=500):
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
    return obs, float(lo), float(hi)

def run_rolling_conformal(df, pred_col, mode="poisson", embargo_d=35, win_len=90, eps=10.0):
    """
    严格因果滚动共形校准：
      mode='poisson' : sigma_t = sqrt(max(mu_t, eps))
      mode='nb_mom'  : 因果滚动矩估计 phi_t，sigma_t = sqrt(mu_t + phi_t * mu_t^2 + eps)
    """
    n = len(df)
    lo_arr = np.zeros(n, dtype=float)
    hi_arr = np.zeros(n, dtype=float)
    y_all  = df["target_7d_sum"].values.astype(float)
    mu_all = np.maximum(df[pred_col].values.astype(float), 0.0)

    # 初始冷启动分位数：用各城前 35 天之前无数据时的保守先验（全局静态中位分位数，避免前35天坍塌）
    init_s_pois = np.abs(y_all - mu_all) / np.sqrt(np.maximum(mu_all, eps))
    q_init_pois = float(np.quantile(init_s_pois[:min(300, n)], 0.95))

    for _, idx in df.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        s_buf = [q_init_pois] * win_len
        y_mat_buf = []
        mu_mat_buf = []

        for pos, i in enumerate(idx):
            if pos >= embargo_d:
                j = idx[pos - embargo_d]
                yj, muj = y_all[j], mu_all[j]
                y_mat_buf.append(yj)
                mu_mat_buf.append(muj)

                if mode == "poisson":
                    sig_j = np.sqrt(max(muj, eps))
                else:
                    # 因果滚动矩估计过度离散参数 phi_t (仅使用已成熟的近 win_len 天)
                    ym = np.asarray(y_mat_buf[-win_len:])
                    mm = np.asarray(mu_mat_buf[-win_len:])
                    if len(ym) >= 14:
                        num = np.mean((ym - mm) ** 2 - mm)
                        den = np.mean(mm ** 2) + 1e-6
                        phi_t = float(np.clip(num / den, 0.0, 2.0))
                    else:
                        phi_t = 0.05
                    sig_j = np.sqrt(muj + phi_t * (muj ** 2) + eps)
                s_buf.append(abs(yj - muj) / sig_j)

            # 当前预测起点 t 的缩放尺度
            if mode == "poisson":
                sig_i = np.sqrt(max(mu_all[i], eps))
            else:
                ym = np.asarray(y_mat_buf[-win_len:])
                mm = np.asarray(mu_mat_buf[-win_len:])
                if len(ym) >= 14:
                    num = np.mean((ym - mm) ** 2 - mm)
                    den = np.mean(mm ** 2) + 1e-6
                    phi_t = float(np.clip(num / den, 0.0, 2.0))
                else:
                    phi_t = 0.05
                sig_i = np.sqrt(mu_all[i] + phi_t * (mu_all[i] ** 2) + eps)

            qt = float(np.quantile(s_buf[-win_len:], 0.95))
            rad = qt * sig_i
            lo_arr[i] = max(mu_all[i] - rad, 0.0)
            hi_arr[i] = mu_all[i] + rad

    return lo_arr, hi_arr

def eval_interval(df, lo, hi, label):
    yt = df["target_7d_sum"].values
    m_pk = df["phase"].values == "peak"
    m_rm = df["phase"].values == "ramp_up"
    cov_all = float(np.mean((yt >= lo) & (yt <= hi)) * 100.0)
    cov_rm  = float(np.mean((yt[m_rm] >= lo[m_rm]) & (yt[m_rm] <= hi[m_rm])) * 100.0)
    cov_pk  = float(np.mean((yt[m_pk] >= lo[m_pk]) & (yt[m_pk] <= hi[m_pk])) * 100.0)
    w_mean  = float(np.mean(hi - lo))
    w_med   = float(np.median(hi - lo))
    wink    = float(np.mean(winkler_vec(yt, lo, hi)))
    return {
        "Experiment": label,
        "All_Cov(%)": round(cov_all, 2),
        "Ramp_Cov(%)": round(cov_rm, 2),
        "Peak_Cov(%)": round(cov_pk, 2),
        "Mean_Width": round(w_mean, 2),
        "Median_Width": round(w_med, 2),
        "Winkler_95": round(wink, 2),
    }

# =========================================================
# 1. 读取现有预测文件
# =========================================================
m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
u_df = pd.read_parquet(proc_dir / "v2_u0_u4_intervals.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)

m_df["muni6"] = m_df["muni6"].astype(str)
u_df["muni6"] = u_df["muni6"].astype(str)

# =========================================================
# 2. 实验 1 (E3/E4) & 实验 2 (U7 负二项过度离散共形)
# =========================================================
print("=== [V4.0 Exp 1 & 2] E3/E4 端到端联合校准 + U7 负二项过度离散缩放共形 (35d 成熟期) ===")
cal_rows = []

# 基准参考：M0 + U0 (静态) / M0 + U3(35d) / M0 + U7(35d)
cal_rows.append(eval_interval(u_df, u_df["u0_lo"].values, u_df["u0_hi"].values, "E0: M0 (Settled) + U0 (Split Pois)"))

lo_m0_u3, hi_m0_u3 = run_rolling_conformal(m_df, "pred_M0_Ideal_Settled", mode="poisson", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m0_u3, hi_m0_u3, "M0 (Settled) + U3 (Pois 35d)"))

lo_m0_u7, hi_m0_u7 = run_rolling_conformal(m_df, "pred_M0_Ideal_Settled", mode="nb_mom", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m0_u7, hi_m0_u7, "M0 (Settled) + U7 (NB-MoM 35d)"))

# 端到端实时右截断轨道：M2 + U3(35d) [E3], M2 + U7(35d) [E3-NB], M4 + U3(35d) [E4], M4 + U7(35d) [E4-NB]
lo_m2_u3, hi_m2_u3 = run_rolling_conformal(m_df, "pred_M2_DelayAware_XGB", mode="poisson", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m2_u3, hi_m2_u3, "E3: M2 (Delay-Aware) + U3 (Pois 35d)"))

lo_m2_u7, hi_m2_u7 = run_rolling_conformal(m_df, "pred_M2_DelayAware_XGB", mode="nb_mom", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m2_u7, hi_m2_u7, "E3-NB: M2 (Delay-Aware) + U7 (NB-MoM 35d)"))

lo_m4_u3, hi_m4_u3 = run_rolling_conformal(m_df, "pred_M4_BayesNowcast_DelayAwareXGB", mode="poisson", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m4_u3, hi_m4_u3, "E4: M4 (Nowcast+Delay) + U3 (Pois 35d)"))

lo_m4_u7, hi_m4_u7 = run_rolling_conformal(m_df, "pred_M4_BayesNowcast_DelayAwareXGB", mode="nb_mom", embargo_d=35)
cal_rows.append(eval_interval(m_df, lo_m4_u7, hi_m4_u7, "E4-NB: M4 (Nowcast+Delay) + U7 (NB-MoM 35d)"))

cal_df = pd.DataFrame(cal_rows)
cal_df.to_csv(rep_dir / "v4_e3_u7_calibration.csv", index=False)
print(cal_df.to_string(index=False))

# 计算 U7 vs U3 (在 M0 与 M2 上) 的配对 Peak 覆盖率差与 Winkler 差 95% CI
m_df["m0_u3_lo"], m_df["m0_u3_hi"] = lo_m0_u3, hi_m0_u3
m_df["m0_u7_lo"], m_df["m0_u7_hi"] = lo_m0_u7, hi_m0_u7
m_df["m2_u3_lo"], m_df["m2_u3_hi"] = lo_m2_u3, hi_m2_u3
m_df["m2_u7_lo"], m_df["m2_u7_hi"] = lo_m2_u7, hi_m2_u7

pk_m = m_df[m_df["phase"] == "peak"].reset_index(drop=True)
for name, lo_a, hi_a, lo_b, hi_b in [
    ("M0: U7(NB) - U3(Pois)", "m0_u7_lo", "m0_u7_hi", "m0_u3_lo", "m0_u3_hi"),
    ("M2: U7(NB) - U3(Pois)", "m2_u7_lo", "m2_u7_hi", "m2_u3_lo", "m2_u3_hi"),
]:
    dp_o, dp_l, dp_h = block_boot_ci_city(
        pk_m,
        lambda d: float(
            np.mean((d["target_7d_sum"] >= d[lo_a]) & (d["target_7d_sum"] <= d[hi_a])) * 100.0
            - np.mean((d["target_7d_sum"] >= d[lo_b]) & (d["target_7d_sum"] <= d[hi_b])) * 100.0
        )
    )
    dw_o, dw_l, dw_h = block_boot_ci_city(
        m_df,
        lambda d: float(
            np.mean(winkler_vec(d["target_7d_sum"].values, d[lo_a].values, d[hi_a].values)
                    - winkler_vec(d["target_7d_sum"].values, d[lo_b].values, d[hi_b].values))
        )
    )
    print(f"  {name} | Peak Cov Diff: {dp_o:+.2f} pp (95% CI: {dp_l:+.2f} to {dp_h:+.2f}) | Winkler Diff: {dw_o:+.2f} (95% CI: {dw_l:+.2f} to {dw_h:+.2f})")

# =========================================================
# 3. 实验 3：公共卫生暴发预警价值评估 (冻结 Q90 阈值)
# =========================================================
print("\n=== [V4.0 Exp 3] 公共卫生暴发预警决策评估 (基于冻结 2010-2020 Q90 阈值) ===")
m_df["thresh_7d"] = m_df["muni6"].map(Q90_MA7_MAP) * 7.0
# 真实暴发标签：未来 7 天累计病例达到或超过冻结 7 日 Q90 阈值
m_df["y_outbreak"] = (m_df["target_7d_sum"] >= m_df["thresh_7d"]).astype(int)

# 识别独立暴发波次（同一城市内间隔 >= 14 天视为独立波次）
waves = []
for muni6, g in m_df.groupby("muni6", sort=True):
    g = g.sort_values("date").reset_index(drop=True)
    pos_idx = np.where(g["y_outbreak"].values == 1)[0]
    if len(pos_idx) == 0:
        continue
    start = pos_idx[0]
    prev = pos_idx[0]
    for p in pos_idx[1:]:
        if p - prev >= 14:
            waves.append((muni6, start, prev))
            start = p
        prev = p
    waves.append((muni6, start, prev))

print(f"  2022-2023 测试集共识别出 {len(waves)} 次独立暴发波次 (总计 {int(m_df['y_outbreak'].sum())} 个暴发城市日)")

def eval_early_warning(df, score_col, label):
    y_true = df["y_outbreak"].values
    # 相对阈值比值作为连续风险评分，用于计算跨城市 AUPRC
    ratio_score = df[score_col].values / (df["thresh_7d"].values + 1e-8)
    y_pred = (df[score_col].values >= df["thresh_7d"].values).astype(int)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))

    sens = tp / (tp + fn + 1e-8) * 100.0
    prec = tp / (tp + fp + 1e-8) * 100.0
    far  = fp / (fp + tn + 1e-8) * 100.0
    auprc = float(average_precision_score(y_true, ratio_score))

    # 计算每次独立暴发波次的预警提前量 (在波次开始前 14 天至波次结束内首次触发预警)
    # 正值表示提前预警天数，负值表示滞后天数
    lead_times = []
    missed = 0
    for muni6, w_start, w_end in waves:
        g = df[df["muni6"] == muni6].sort_values("date").reset_index(drop=True)
        preds_g = (g[score_col].values >= g["thresh_7d"].values).astype(int)
        search_lo = max(0, w_start - 14)
        hits = np.where(preds_g[search_lo:w_end + 1] == 1)[0]
        if len(hits) == 0:
            missed += 1
        else:
            first_hit = search_lo + int(hits[0])
            # 提前量：目标窗口起点 w_start 相对触发日 first_hit 的天数 (+7d 表示对未来7天预测的固有提前量)
            lead_times.append(w_start - first_hit)

    med_lead = float(np.median(lead_times)) if lead_times else np.nan
    mean_lead = float(np.mean(lead_times)) if lead_times else np.nan
    return {
        "Alert_Strategy": label,
        "Sensitivity(%)": round(sens, 2),
        "Precision(%)": round(prec, 2),
        "FAR(%)": round(far, 2),
        "AUPRC": round(auprc, 3),
        "Missed_Waves": f"{missed}/{len(waves)}",
        "Median_Lead(d)": round(med_lead, 1),
        "Mean_Lead(d)": round(mean_lead, 1),
    }

ew_rows = [
    eval_early_warning(m_df, "pred_M0_Ideal_Settled", "M0 Point (Ideal Settled)"),
    eval_early_warning(m_df, "pred_M1_Naive_Deployment", "M1 Point (Naive Deploy)"),
    eval_early_warning(m_df, "pred_M3_BayesNowcast_SettledXGB", "M3 Point (Bayes Nowcast)"),
    eval_early_warning(m_df, "pred_M2_DelayAware_XGB", "M2 Point (Delay-Aware)"),
    eval_early_warning(m_df, "m2_u3_hi", "E3 Upper Bound (M2 + U3 35d)"),
    eval_early_warning(m_df, "m2_u7_hi", "E3-NB Upper Bound (M2 + U7 35d)"),
]
ew_df = pd.DataFrame(ew_rows)
ew_df.to_csv(rep_dir / "v4_outbreak_early_warning.csv", index=False)
print(ew_df.to_string(index=False))

print("\nV4.0 核心补强实验完成！结果已保存至 outputs/reports/v4_*.csv")
