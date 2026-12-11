import shutil
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
fig_dir  = Path("outputs/figures")
pkg_png  = Path("Submission_Package_Dengue_Brazil_V4.0/02_Figures_PNG_300DPI")
pkg_pdf  = Path("Submission_Package_Dengue_Brazil_V4.0/03_Figures_Vector_PDF")
fig_dir.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 8.8,
    "axes.titlesize": 10.0,
    "axes.titleweight": "bold",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

C_BLUE   = "#0072B2"
C_TEAL   = "#009E73"
C_ORANGE = "#D55E00"
C_AMBER  = "#E69F00"
C_PURPLE = "#7E2F8E"
C_GRAY   = "#64748B"
C_DARK   = "#1E293B"

def sync_fig(fig, out_stem, pkg_stem):
    p_png = fig_dir / f"{out_stem}.png"
    p_pdf = fig_dir / f"{out_stem}.pdf"
    fig.savefig(p_png, dpi=300)
    fig.savefig(p_pdf)
    plt.close(fig)
    if pkg_png.exists() and pkg_pdf.exists():
        shutil.copy2(p_png, pkg_png / f"{pkg_stem}.png")
        shutil.copy2(p_pdf, pkg_pdf / f"{pkg_stem}.pdf")
    print(f"[SAVED & SYNCED] {out_stem} -> {pkg_stem}")

# =========================================================
# 0. 加载数据并挑选 2022 年典型暴发城市用于轨迹图
# =========================================================
feat_df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
feat_df["muni6"] = feat_df["muni6"].astype(str)
pop_col = next(c for c in feat_df.columns if c.lower() in ("pop", "population", "pop_est", "pop_2022"))
if "nowcast_7d_sum" in feat_df.columns:
    feat_df["pred_B1_AdjPersist"] = np.maximum(feat_df["nowcast_7d_sum"].values.astype(float), 0.0)
else:
    feat_df["pred_B1_AdjPersist"] = np.maximum(feat_df["nowcast_7d_inc"].values.astype(float) * feat_df[pop_col].values / 100000.0, 0.0)

m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet")
m_df["date"] = pd.to_datetime(m_df["date"])
m_df["muni6"] = m_df["muni6"].astype(str)
m_df = m_df.merge(feat_df[["muni6", "date", "pred_B1_AdjPersist"]], on=["muni6", "date"], how="inner")
m_df = m_df.sort_values(["muni6", "date"]).reset_index(drop=True)

# 选 2022 年峰值最高的城市
m22 = m_df[m_df["date"].dt.year == 2022]
top_muni = m22.groupby("muni6")["target_7d_sum"].max().idxmax()
sub_city = m_df[m_df["muni6"] == top_muni].sort_values("date").reset_index(drop=True)
city_name = sub_city["city"].iloc[0]

def run_local_conformal_single(y_all, mu_all, mode="nb_mom", embargo_d=35, win_len=90, eps=10.0):
    n = len(y_all)
    lo_arr, hi_arr = np.zeros(n), np.zeros(n)
    q_init = float(np.quantile(np.abs(y_all[:min(300, n)] - mu_all[:min(300, n)]) / np.sqrt(np.maximum(mu_all[:min(300, n)], eps)), 0.95))
    s_buf = [q_init] * win_len
    ym_buf, mm_buf = [], []
    for pos in range(n):
        if pos >= embargo_d:
            j = pos - embargo_d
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
            sig_i = np.sqrt(max(mu_all[pos], eps))
        else:
            ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
            phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
            sig_i = np.sqrt(mu_all[pos] + phi * (mu_all[pos] ** 2) + eps)
        rad = float(np.quantile(s_buf[-win_len:], 0.95)) * sig_i
        lo_arr[pos] = max(mu_all[pos] - rad, 0.0)
        hi_arr[pos] = mu_all[pos] + rad
    return lo_arr, hi_arr

y_c = sub_city["target_7d_sum"].values.astype(float)
sub_city["lo_e3"],   sub_city["hi_e3"]   = run_local_conformal_single(y_c, np.maximum(sub_city["pred_M2_DelayAware_XGB"].values, 0.0), mode="poisson")
sub_city["lo_e3nb"], sub_city["hi_e3nb"] = run_local_conformal_single(y_c, np.maximum(sub_city["pred_M2_DelayAware_XGB"].values, 0.0), mode="nb_mom")
sub_city["lo_b1u7"], sub_city["hi_b1u7"] = run_local_conformal_single(y_c, np.maximum(sub_city["pred_B1_AdjPersist"].values, 0.0), mode="nb_mom")

peak_dt = sub_city.loc[sub_city["date"].dt.year == 2022].sort_values("target_7d_sum").iloc[-1]["date"]
wave_df = sub_city[(sub_city["date"] >= peak_dt - pd.Timedelta(days=60)) & (sub_city["date"] <= peak_dt + pd.Timedelta(days=60))]

# =========================================================
# FIGURE 4: Reporting-Delay Benchmark & Real-Time Baselines
# =========================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.1), gridspec_kw={"width_ratios": [1.22, 1.0]}, facecolor="white")

labels_f4 = [
    "M0: Ideal Settled\n(Reference)",
    "M2: Delay-Aware\nXGBoost",
    "M4: Nowcast +\nDelay-Aware XGB",
    "B1: Nowcast-Adj\nPersistence",
    "M3: Plug-in\nNowcast + XGB",
    "Raw Real-Time\nPersistence",
    "M1: Naive\nDeployment",
]
ov_wape = np.array([14.24, 24.14, 24.16, 25.33, 31.95, 53.37, 67.72])
ov_lo   = np.array([13.49, 22.14, 22.34, 23.27, 29.85, 51.31, 65.01])
ov_hi   = np.array([15.03, 26.02, 25.85, 27.63, 34.18, 55.34, 70.10])
pk_wape = np.array([12.51, 23.85, 23.72, 21.55, 28.91, 54.63, 76.54])

y_idx = np.arange(len(labels_f4))[::-1]
bh = 0.36
ax1.barh(y_idx + bh/2, ov_wape, height=bh, xerr=[ov_wape - ov_lo, ov_hi - ov_wape],
         color=C_BLUE, edgecolor=C_DARK, lw=0.6, capsize=2.5, error_kw={"lw": 1.0, "ecolor": C_DARK},
         label="Overall Micro-WAPE (95% CI)")
ax1.barh(y_idx - bh/2, pk_wape, height=bh, color=C_AMBER, edgecolor=C_DARK, lw=0.6, alpha=0.92,
         label="Epidemic Peak WAPE")

for i in range(len(labels_f4)):
    ax1.text(ov_hi[i] + 1.0, y_idx[i] + bh/2, f"{ov_wape[i]:.1f}%", va="center", ha="left", fontsize=7.6, fontweight="bold", color=C_BLUE)
    ax1.text(pk_wape[i] + 1.0, y_idx[i] - bh/2, f"{pk_wape[i]:.1f}%", va="center", ha="left", fontsize=7.6, color="#9A5B00")

ax1.set_yticks(y_idx)
ax1.set_yticklabels(labels_f4, fontsize=8.0)
ax1.set_xlim(0, 86)
ax1.set_xlabel("Weighted Absolute Percentage Error (WAPE, %; Lower is Better)")
ax1.set_title("Real-Time Reporting-Delay Tracks & Persistence Baselines", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.8)
ax1.grid(axis="x", linestyle="--", alpha=0.35)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: 2022 Wave Trajectory
ax2.plot(wave_df["date"], wave_df["target_7d_sum"], color=C_DARK, lw=2.2, label="Observed Settled 7-d Cases", zorder=5)
ax2.plot(wave_df["date"], wave_df["pred_M2_DelayAware_XGB"], color=C_BLUE, lw=1.9, label="M2: Delay-Aware XGBoost", zorder=4)
ax2.plot(wave_df["date"], wave_df["pred_B1_AdjPersist"], color=C_TEAL, lw=1.6, ls="--", label="B1: Nowcast-Adj Persistence", zorder=3)
ax2.plot(wave_df["date"], wave_df["pred_M1_Naive_Deployment"], color=C_ORANGE, lw=1.6, ls=":", label="M1: Naive Deployment", zorder=2)
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
ax2.xaxis.set_major_locator(mdates.WeekdayLocator(interval=3))
ax2.set_ylabel("7-Day Cumulative Confirmed Cases")
ax2.set_title(f"2022 Outbreak Wave Trajectory ({city_name})", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.6)
ax2.grid(True, linestyle="--", alpha=0.35)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
sync_fig(fig, "V2_Figure_Nowcasting_M0_M4", "Figure_4_Nowcasting_Delay_Benchmark_M0_M4")

# =========================================================
# FIGURE 5: Finalized vs Real-Time LOCO-CV Forest Plot
# =========================================================
cities_f5 = [
    "Manaus (Af)", "Fortaleza (As)", "Recife (Am)", "Belo Horizonte (Cwa)",
    "Rio de Janeiro (Aw)", "São Paulo (Cfa)", "Goiânia (Aw)", "Brasília (Aw)", "Pooled Micro-WAPE"
]
# Finalized Zero-Shot - M0 (from Table 3 Panel A)
fin_est = np.array([ 3.47,  0.14,  0.89, -1.26,  0.89,  4.19,  2.40,  0.62,  1.39])
fin_lo  = np.array([ 1.65, -0.33, -0.04, -3.44, -0.18,  1.72,  0.89, -0.43,  0.82])
fin_hi  = np.array([ 5.57,  0.63,  1.99,  0.79,  2.05,  6.84,  4.04,  1.46,  2.01])

# Real-Time E5 - M2 (from Table 3 Panel B)
rt_est  = np.array([25.19,  4.09, -1.26, -4.21,  8.33, 12.45, -2.89,  2.85,  2.74])
rt_lo   = np.array([17.63,  0.43, -4.58, -8.31,  3.26,  7.63, -7.62, -0.26,  0.44])
rt_hi   = np.array([33.51,  7.67,  1.44,  0.94, 13.89, 16.25,  3.82,  5.10,  5.14])

# Real-Time Few-Shot Adaptation E6 - E5 (from Table 3 Panel B)
fs_est  = np.array([-12.86,  1.34,  7.84, -1.33, -1.93, -10.22,  1.33, -1.33, -1.38])
fs_lo   = np.array([-17.32, -0.63,  0.65, -2.63, -3.14, -15.38, -0.47, -2.33, -2.48])
fs_hi   = np.array([ -9.23,  3.09, 15.63, -0.12, -0.97,  -2.83,  3.10, -0.20, -0.36])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), sharey=True, facecolor="white")
yp = np.arange(len(cities_f5))[::-1]

# Panel A: Zero-Shot Transfer Gap
ax1.axvline(0.0, color=C_DARK, ls="--", lw=1.1, zorder=1)
ax1.axhline(0.5, color="#CBD5E1", lw=1.0, ls="-")
ax1.errorbar(fin_est, yp + 0.16, xerr=[fin_est - fin_lo, fin_hi - fin_est],
             fmt="o", color=C_GRAY, ecolor=C_GRAY, capsize=2.8, lw=1.4, ms=5.5, label="Finalized (LOCO − M0)")
ax1.errorbar(rt_est, yp - 0.16, xerr=[rt_est - rt_lo, rt_hi - rt_est],
             fmt="s", color=C_BLUE, ecolor=C_BLUE, capsize=2.8, lw=1.6, ms=5.8, label="Real-Time (E5 − M2)")

for i in range(len(cities_f5)):
    ax1.text(rt_hi[i] + 0.8, yp[i] - 0.16, f"{rt_est[i]:+.1f}", va="center", ha="left", fontsize=7.4, fontweight="bold", color=C_BLUE)

ax1.set_yticks(yp)
ax1.set_yticklabels(cities_f5, fontsize=8.4)
ax1.get_yticklabels()[-1].set_fontweight("bold")
ax1.set_xlim(-11, 39)
ax1.set_xlabel("Zero-Shot Transfer Gap (Δ WAPE, pp; Lower = Better Transfer)")
ax1.set_title("Spatial Transfer Gap: Finalized vs. Real-Time (95% CI)", loc="left", pad=26)
ax1.text(-0.06, 1.11, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.8)
ax1.grid(axis="x", linestyle="--", alpha=0.35)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: Real-Time 1-Year Few-Shot Adaptation (E6 - E5)
ax2.axvline(0.0, color=C_DARK, ls="--", lw=1.1, zorder=1)
ax2.axhline(0.5, color="#CBD5E1", lw=1.0, ls="-")
ax2.axvspan(-20, 0, color="#ECFDF5", alpha=0.45, zorder=0)

for i in range(len(cities_f5)):
    col = C_TEAL if fs_est[i] < 0 else C_ORANGE
    ax2.errorbar(fs_est[i], yp[i], xerr=[[fs_est[i] - fs_lo[i]], [fs_hi[i] - fs_est[i]]],
                 fmt="D" if i == len(cities_f5) - 1 else "o", color=col, ecolor=col,
                 capsize=3.0, lw=1.7, ms=6.2 if i == len(cities_f5) - 1 else 5.5)
    offset = -0.8 if fs_est[i] < 0 else 0.8
    ha = "right" if fs_est[i] < 0 else "left"
    anchor = fs_lo[i] + offset if fs_est[i] < 0 else fs_hi[i] + offset
    ax2.text(anchor, yp[i], f"{fs_est[i]:+.2f} pp", va="center", ha=ha, fontsize=7.6, fontweight="bold", color=col)

ax2.text(-19.2, len(cities_f5) - 0.35, "← Adaptation Improves Accuracy", fontsize=7.8, fontweight="bold", color=C_TEAL, ha="left")
ax2.text(18.5,  len(cities_f5) - 0.35, "Degrades →", fontsize=7.8, fontweight="bold", color=C_ORANGE, ha="right")
ax2.set_xlim(-22.5, 20.5)
ax2.set_xlabel("1-Year Local Adaptation Effect (E6 − E5, pp; Negative = Gain)")
ax2.set_title("Real-Time Few-Shot Adaptation (Pooled: −1.38 pp, p_holm=0.030)", loc="left", pad=26)
ax2.text(-0.06, 1.11, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.grid(axis="x", linestyle="--", alpha=0.35)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
sync_fig(fig, "V2_Figure_LOCO_CrossCity", "Figure_5_LOCO_Cross_City_Generalization")

# =========================================================
# FIGURE 6: Peak Coverage vs Winkler Trade-Off & Real-Time Envelopes
# =========================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.2), gridspec_kw={"width_ratios": [1.15, 1.0]}, facecolor="white")

# Panel A: Trade-off scatter (Peak Coverage vs Winkler_95)
pts = [
    # (label, peak_cov, winkler, color, marker, dx, dy)
    ("M0+U3 (Pois)",       75.25, 424.53, C_GRAY,   "^",  1.0,  18),
    ("M0+U7 (NB)",         95.51, 320.54, C_GRAY,   "o", -1.2, -32),
    ("B1-U3 (Pois)",       82.05, 666.36, C_TEAL,   "^",  1.0,  16),
    ("B1-U7 (NB)",         97.97, 623.23, C_TEAL,   "o", -1.2,  22),
    ("E3 (M2+U3)",         74.10, 811.18, C_BLUE,   "^",  1.0,  12),
    ("E3-NB (M2+U7)",      92.19, 492.31, C_BLUE,   "o",  0.8,  20),
    ("E4-NB (M4+U7)",      91.61, 475.10, C_BLUE,   "s", -1.2, -30),
    ("E5-Pois",            65.41, 791.00, C_ORANGE, "^",  1.0, -25),
    ("E5-NB-Global",       89.58, 459.92, C_ORANGE, "D", -1.2, -32),
    ("E5-NB-Local",        93.63, 554.47, C_ORANGE, "o",  0.8,  18),
    ("E6-NB",              89.58, 502.86, C_PURPLE, "s", -1.2,  20),
]

ax1.axvline(95.0, color=C_DARK, ls="--", lw=1.1, alpha=0.7)
ax1.axvspan(88.0, 100.5, ymin=0.0, ymax=0.42, color="#EFF6FF", alpha=0.55, zorder=0)
ax1.text(99.5, 265, "Optimal Zone\n(High Coverage + Sharp Intervals)", ha="right", va="bottom",
         fontsize=7.6, fontweight="bold", color=C_BLUE)

for lbl, pk, wk, col, mk, dx, dy in pts:
    ax1.scatter(pk, wk, color=col, marker=mk, s=78, edgecolor="white", lw=0.8, zorder=4)
    ha = "left" if dx >= 0 else "right"
    ax1.annotate(lbl, (pk, wk), xytext=(pk + dx, wk + dy), ha=ha, va="center",
                 fontsize=7.4, fontweight="bold" if "NB" in lbl or "U7" in lbl else "normal",
                 color=col, arrowprops={"arrowstyle": "-", "color": col, "lw": 0.6, "alpha": 0.6})

# 简易图例说明形状
ax1.scatter([], [], color=C_DARK, marker="^", s=55, label="Poisson Conformal (U3)")
ax1.scatter([], [], color=C_DARK, marker="o", s=55, label="NB-Scaled Conformal (U7)")
ax1.scatter([], [], color=C_ORANGE, marker="D", s=55, label="Source-City Cold-Start (E5-NB-Global)")
ax1.set_xlim(62, 101)
ax1.set_ylim(250, 880)
ax1.set_xlabel("Epidemic Peak-Phase Empirical Coverage (%; Nominal = 95%)")
ax1.set_ylabel("95% Winkler Interval Score (Lower = Better)")
ax1.set_title("Peak Coverage vs. Sharpness Trade-Off (35-Day Embargo)", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="lower left", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.4)
ax1.grid(True, linestyle="--", alpha=0.35)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: Real-Time 95% Interval Envelopes (E3-NB vs E3 vs B1-U7 upper)
ax2.fill_between(wave_df["date"], wave_df["lo_e3nb"], wave_df["hi_e3nb"], color=C_BLUE, alpha=0.22, label="E3-NB (M2 + U7 35d) 95% PI")
ax2.fill_between(wave_df["date"], wave_df["lo_e3"],   wave_df["hi_e3"],   color=C_ORANGE, alpha=0.26, label="E3 (M2 + U3 Pois) 95% PI")
ax2.plot(wave_df["date"], wave_df["hi_b1u7"], color=C_TEAL, lw=1.4, ls="--", label="B1-U7 Upper Bound (Wider)")
ax2.plot(wave_df["date"], wave_df["target_7d_sum"], color=C_DARK, lw=2.0, label="Observed Settled 7-d Cases", zorder=5)
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
ax2.xaxis.set_major_locator(mdates.WeekdayLocator(interval=3))
ax2.set_ylabel("7-Day Cumulative Confirmed Cases")
ax2.set_title(f"Real-Time 95% Interval Envelopes ({city_name}, 2022)", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.4)
ax2.grid(True, linestyle="--", alpha=0.35)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
sync_fig(fig, "V2_Figure_Uncertainty_U0_U4", "Figure_6_Uncertainty_Calibration_U7_E3NB")

print("\nFigure 4, 5, 6 全部重绘并同步至投稿包完成！")
