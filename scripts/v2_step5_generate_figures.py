from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
fig_dir  = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)

# 色盲友好配色（Okabe-Ito）
C_BLUE   = "#0072B2"
C_ORANGE = "#E69F00"
C_GREEN  = "#009E73"
C_RED    = "#D55E00"
C_PURPLE = "#CC79A7"
C_GRAY   = "#6B7280"
C_DARK   = "#1F2933"

# =========================================================
# Figure V2-1: M0–M4 报告延迟与贝叶斯 Nowcasting 对比
# =========================================================
m_res = pd.read_csv(rep_dir / "v2_m0_m4_results.csv")
m_pred = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet")
m_pred["date"] = pd.to_datetime(m_pred["date"])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.8), gridspec_kw={"width_ratios": [1.15, 1.0]}, facecolor="white")

labels_m = ["M0\nIdeal\nSettled", "M1\nNaive\nDeploy", "M2\nDelay-Aware\nXGB", "M3\nBayes\nNowcast", "M4\nNowcast +\nDelay-Aware"]
x = np.arange(len(labels_m))
w = 0.25

b1 = ax1.bar(x - w, m_res["All_WAPE(%)"],  width=w, color=C_BLUE,   edgecolor=C_DARK, lw=0.6, label="Overall WAPE (%)")
b2 = ax1.bar(x,     m_res["Ramp_WAPE(%)"], width=w, color=C_ORANGE, edgecolor=C_DARK, lw=0.6, label="Ramp-up WAPE (%)")
b3 = ax1.bar(x + w, m_res["Peak_WAPE(%)"], width=w, color=C_RED,    edgecolor=C_DARK, lw=0.6, label="Peak WAPE (%)")

for bars in (b1, b2, b3):
    for bar in bars:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 1.1, f"{h:.1f}", ha="center", va="bottom", fontsize=7.2, fontweight="bold")

# 显著性标注（M3 vs M1, M4 vs M3）
ax1.annotate("", xy=(1, 82), xytext=(3, 82), arrowprops=dict(arrowstyle="|-|", color=C_DARK, lw=1.0))
ax1.text(2.0, 83.2, "M3 vs M1: −35.8% WAPE (p_holm = 0.005)", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=C_DARK)
ax1.annotate("", xy=(3, 44), xytext=(4, 44), arrowprops=dict(arrowstyle="|-|", color=C_BLUE, lw=1.0))
ax1.text(3.5, 45.2, "M4 vs M3\np_holm=0.005", ha="center", va="bottom", fontsize=7.3, fontweight="bold", color=C_BLUE)

ax1.set_xticks(x)
ax1.set_xticklabels(labels_m)
ax1.set_ylabel("Weighted Absolute Percentage Error (%)")
ax1.set_ylim(0, 92)
ax1.set_title("Dual-Track Right-Truncation Performance (M0–M4)", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#D0D7DE")
ax1.grid(axis="y", linestyle="--", alpha=0.3)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: 选取测试集病例量最高的城市 2022 暴发波段
top_city = m_pred.groupby("city")["target_7d_sum"].sum().idxmax()
sub_c = m_pred[(m_pred["city"] == top_city) & (m_pred["date"] >= "2022-02-01") & (m_pred["date"] <= "2022-07-15")].sort_values("date")

ax2.plot(sub_c["date"], sub_c["target_7d_sum"], color=C_DARK, lw=2.0, label="Observed Settled (7-day)")
ax2.plot(sub_c["date"], sub_c["pred_M1_Naive_Deployment"], color=C_RED, lw=1.5, ls=":", label="M1: Naive Deploy")
ax2.plot(sub_c["date"], sub_c["pred_M3_BayesNowcast_SettledXGB"], color=C_ORANGE, lw=1.5, ls="--", label="M3: Bayes Nowcast")
ax2.plot(sub_c["date"], sub_c["pred_M4_BayesNowcast_DelayAwareXGB"], color=C_BLUE, lw=1.8, label="M4: Nowcast + Delay-Aware")

ax2.set_title(f"Real-Time Outbreak Wave Trajectory ({top_city}, 2022)", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.set_ylabel("7-Day Cumulative Confirmed Cases")
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax2.xaxis.set_major_locator(mdates.MonthLocator())
ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#D0D7DE")
ax2.grid(True, linestyle="--", alpha=0.3)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
fig.savefig(fig_dir / "V2_Figure_Nowcasting_M0_M4.png", dpi=300)
fig.savefig(fig_dir / "V2_Figure_Nowcasting_M0_M4.pdf")
plt.close(fig)

# =========================================================
# Figure V2-2: 8 折 LOCO-CV 跨城市泛化能力
# =========================================================
loco = pd.read_csv(rep_dir / "v2_loco_cv_results.csv")
loco_cities = loco[~loco["City"].str.contains("Average")].sort_values("LOCO_ZeroShot_WAPE(%)", ascending=True).reset_index(drop=True)
macro_row = loco[loco["City"].str.contains("Macro")].iloc[0]
plot_df = pd.concat([loco_cities, pd.DataFrame([macro_row])], ignore_index=True)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.9), gridspec_kw={"width_ratios": [1.3, 0.9]}, facecolor="white")

y_pos = np.arange(len(plot_df))
h = 0.21

ax1.barh(y_pos + 1.5*h, plot_df["Persist_WAPE(%)"],         height=h, color="#D1D5DB", edgecolor=C_DARK, lw=0.5, label="7-Day Persistence")
ax1.barh(y_pos + 0.5*h, plot_df["LOCO_ZeroShot_WAPE(%)"],   height=h, color=C_ORANGE,  edgecolor=C_DARK, lw=0.5, label="LOCO Zero-Shot (Unseen City)")
ax1.barh(y_pos - 0.5*h, plot_df["LOCO_FewShot1yr_WAPE(%)"], height=h, color=C_BLUE,    edgecolor=C_DARK, lw=0.5, label="LOCO Few-Shot (1-yr Calib.)")
ax1.barh(y_pos - 1.5*h, plot_df["InDomain_Global_WAPE(%)"], height=h, color=C_GREEN,   edgecolor=C_DARK, lw=0.5, label="In-Domain Global (Upper Bound)")

ax1.axhline(len(plot_df) - 1.5, color=C_DARK, ls="--", lw=0.9, alpha=0.6)
ax1.set_yticks(y_pos)
ax1.set_yticklabels(plot_df["City"])
ax1.invert_yaxis()
ax1.set_xlabel("7-Day Cumulative WAPE (%)")
ax1.set_title("8-Fold Leave-One-City-Out (LOCO-CV) Accuracy", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#D0D7DE")
ax1.grid(axis="x", linestyle="--", alpha=0.3)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: 零样本 vs 少样本相对 In-Domain 的迁移损耗
gap_zs = loco_cities["LOCO_ZeroShot_WAPE(%)"] - loco_cities["InDomain_Global_WAPE(%)"]
gap_fs = loco_cities["LOCO_FewShot1yr_WAPE(%)"] - loco_cities["InDomain_Global_WAPE(%)"]
y2 = np.arange(len(loco_cities))

ax2.axvline(0.0, color=C_DARK, lw=1.0, ls="-")
for i in range(len(loco_cities)):
    ax2.plot([gap_zs.iloc[i], gap_fs.iloc[i]], [y2[i], y2[i]], color=C_GRAY, lw=1.5, zorder=2)
ax2.scatter(gap_zs, y2, color=C_ORANGE, edgecolor=C_DARK, s=65, zorder=4, label="Zero-Shot Gap")
ax2.scatter(gap_fs, y2, color=C_BLUE,   edgecolor=C_DARK, s=65, zorder=4, label="Few-Shot (1-yr) Gap")

ax2.set_yticks(y2)
ax2.set_yticklabels(loco_cities["City"])
ax2.invert_yaxis()
ax2.set_xlabel("Transfer Gap vs. In-Domain Global (Δ WAPE, %)")
ax2.set_title("Transfer Gap & 1-Year Few-Shot Recovery", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#D0D7DE")
ax2.grid(axis="x", linestyle="--", alpha=0.3)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
fig.savefig(fig_dir / "V2_Figure_LOCO_CrossCity.png", dpi=300)
fig.savefig(fig_dir / "V2_Figure_LOCO_CrossCity.pdf")
plt.close(fig)

# =========================================================
# Figure V2-3: U0–U4 预测区间覆盖率与 Winkler Score 对比
# =========================================================
u_res = pd.read_csv(rep_dir / "v2_u0_u4_uncertainty_results.csv")
u_int = pd.read_parquet(proc_dir / "v2_u0_u4_intervals.parquet")
u_int["date"] = pd.to_datetime(u_int["date"])

# 快速重建 U3 (90天滚动窗口共形，严格 7 天隔离) 供 Panel B 可视化
u_int = u_int.sort_values(["muni6", "date"]).reset_index(drop=True)
q95_init = float(np.median((u_int["u0_hi"] - u_int["y_hat_pois"]) / np.sqrt(np.maximum(u_int["y_hat_pois"], 10.0))))
s_te = np.abs(u_int["target_7d_sum"].values - u_int["y_hat_pois"].values) / np.sqrt(np.maximum(u_int["y_hat_pois"].values, 10.0))
u3_lo = np.zeros(len(u_int))
u3_hi = np.zeros(len(u_int))
for _, idx in u_int.groupby("muni6").groups.items():
    idx = np.asarray(idx)
    buf = [q95_init] * 90
    for pos, i in enumerate(idx):
        if pos >= 7:
            buf.append(float(s_te[idx[pos - 7]]))
        ql = float(np.quantile(buf[-90:], 0.95))
        rad = ql * np.sqrt(max(u_int["y_hat_pois"].iloc[i], 10.0))
        u3_lo[i] = max(u_int["y_hat_pois"].iloc[i] - rad, 0.0)
        u3_hi[i] = u_int["y_hat_pois"].iloc[i] + rad
u_int["u3_lo"], u_int["u3_hi"] = u3_lo, u3_hi

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.8), gridspec_kw={"width_ratios": [1.15, 1.0]}, facecolor="white")

u_labels = ["U0\nSplit Pois.\n(V1)", "U1\nXGB\nQuantile", "U2\nCQR\nIncidence", "U3\nRolling\nConformal", "U4\nACI\n(CQR)"]
xu = np.arange(len(u_labels))
wu = 0.25

ax1.bar(xu - wu, u_res["All_Cov(%)"],  width=wu, color=C_BLUE,   edgecolor=C_DARK, lw=0.6, label="Overall Coverage (%)")
ax1.bar(xu,      u_res["Ramp_Cov(%)"], width=wu, color=C_ORANGE, edgecolor=C_DARK, lw=0.6, label="Ramp-up Coverage (%)")
ax1.bar(xu + wu, u_res["Peak_Cov(%)"], width=wu, color=C_RED,    edgecolor=C_DARK, lw=0.6, label="Peak Coverage (%)")
ax1.axhline(95.0, color=C_DARK, ls="--", lw=1.1, label="Nominal 95% Target")

# 在柱顶标注 Peak 覆盖率与 Winkler Score
for i, row in u_res.iterrows():
    ax1.text(xu[i] + wu, row["Peak_Cov(%)"] + 1.0, f"{row['Peak_Cov(%)']:.1f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=C_RED)
    ax1.text(xu[i], 6.0, f"Winkler:\n{row['Winkler_95']:.0f}", ha="center", va="bottom", fontsize=6.9,
             bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#CCCCCC", alpha=0.9))

ax1.set_xticks(xu)
ax1.set_xticklabels(u_labels)
ax1.set_ylabel("Empirical Coverage (%)")
ax1.set_ylim(0, 112)
ax1.set_title("95% Interval Coverage & Winkler Score (U0–U4)", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor="#D0D7DE", fontsize=7.6)
ax1.grid(axis="y", linestyle="--", alpha=0.3)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: 高峰暴发波段 U0 vs U3 区间包络对比
sub_u = u_int[(u_int["city"] == top_city) & (u_int["date"] >= "2022-02-15") & (u_int["date"] <= "2022-06-30")].sort_values("date")
ax2.fill_between(sub_u["date"], sub_u["u3_lo"], sub_u["u3_hi"], color=C_BLUE, alpha=0.22, label="U3: 90-Day Rolling Conformal (88.4% Peak)")
ax2.fill_between(sub_u["date"], sub_u["u0_lo"], sub_u["u0_hi"], color=C_ORANGE, alpha=0.30, label="U0: V1 Split Conformal (70.2% Peak)")
ax2.plot(sub_u["date"], sub_u["target_7d_sum"], color=C_DARK, lw=1.9, label="Observed 7-Day Cases")
ax2.plot(sub_u["date"], sub_u["y_hat_pois"], color=C_BLUE, lw=1.3, ls="--", label="Point Forecast (XGB-B)")

ax2.set_title(f"Peak-Phase Interval Envelopes: U3 vs. U0 ({top_city}, 2022)", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.set_ylabel("7-Day Cumulative Confirmed Cases")
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax2.xaxis.set_major_locator(mdates.MonthLocator())
ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#D0D7DE", fontsize=7.6)
ax2.grid(True, linestyle="--", alpha=0.3)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
fig.savefig(fig_dir / "V2_Figure_Uncertainty_U0_U4.png", dpi=300)
fig.savefig(fig_dir / "V2_Figure_Uncertainty_U0_U4.pdf")
plt.close(fig)

print("完成！V2 三张 300 DPI 核心配图（PNG + PDF）已保存至 outputs/figures/：")
for p in sorted(fig_dir.glob("V2_Figure_*.png")):
    print(" ", p)
