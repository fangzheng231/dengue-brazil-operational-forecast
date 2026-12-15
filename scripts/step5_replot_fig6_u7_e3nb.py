from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
fig_dir  = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)

def run_rolling_conformal(df, pred_col, mode="poisson", embargo_d=35, win_len=90, eps=10.0):
    n = len(df)
    lo_arr = np.zeros(n, dtype=float)
    hi_arr = np.zeros(n, dtype=float)
    y_all  = df["target_7d_sum"].values.astype(float)
    mu_all = np.maximum(df[pred_col].values.astype(float), 0.0)

    init_s_pois = np.abs(y_all - mu_all) / np.sqrt(np.maximum(mu_all, eps))
    q_init_pois = float(np.quantile(init_s_pois[:min(300, n)], 0.95))

    for _, idx in df.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        s_buf = [q_init_pois] * win_len
        y_mat_buf, mu_mat_buf = [], []

        for pos, i in enumerate(idx):
            if pos >= embargo_d:
                j = idx[pos - embargo_d]
                yj, muj = y_all[j], mu_all[j]
                y_mat_buf.append(yj)
                mu_mat_buf.append(muj)

                if mode == "poisson":
                    sig_j = np.sqrt(max(muj, eps))
                else:
                    ym = np.asarray(y_mat_buf[-win_len:])
                    mm = np.asarray(mu_mat_buf[-win_len:])
                    if len(ym) >= 14:
                        phi_t = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0))
                    else:
                        phi_t = 0.05
                    sig_j = np.sqrt(muj + phi_t * (muj ** 2) + eps)
                s_buf.append(abs(yj - muj) / sig_j)

            if mode == "poisson":
                sig_i = np.sqrt(max(mu_all[i], eps))
            else:
                ym = np.asarray(y_mat_buf[-win_len:])
                mm = np.asarray(mu_mat_buf[-win_len:])
                if len(ym) >= 14:
                    phi_t = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0))
                else:
                    phi_t = 0.05
                sig_i = np.sqrt(mu_all[i] + phi_t * (mu_all[i] ** 2) + eps)

            qt = float(np.quantile(s_buf[-win_len:], 0.95))
            rad = qt * sig_i
            lo_arr[i] = max(mu_all[i] - rad, 0.0)
            hi_arr[i] = mu_all[i] + rad

    return lo_arr, hi_arr

# 1. 读取数据与 V4 校准结果
m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
m_df["date"] = pd.to_datetime(m_df["date"])
m_df["muni6"] = m_df["muni6"].astype(str)

cal_df = pd.read_csv(rep_dir / "v4_e3_u7_calibration.csv")
u_res  = pd.read_csv(rep_dir / "v2_u0_u4_uncertainty_results.csv")

# 重算端到端 E3 (M2+U3 35d) 与 E3-NB (M2+U7 35d) 区间用于 Panel B 轨迹展示
m_df["e3_lo"],    m_df["e3_hi"]    = run_rolling_conformal(m_df, "pred_M2_DelayAware_XGB", mode="poisson", embargo_d=35)
m_df["e3nb_lo"],  m_df["e3nb_hi"]  = run_rolling_conformal(m_df, "pred_M2_DelayAware_XGB", mode="nb_mom",  embargo_d=35)

# 2. 组装 Panel A 指标
def get_cal(substr):
    return cal_df.loc[cal_df["Experiment"].str.contains(substr, regex=False)].iloc[0]

r_e0   = get_cal("E0: M0")
r_m0u3 = get_cal("M0 (Settled) + U3")
r_m0u7 = get_cal("M0 (Settled) + U7")
r_e3   = get_cal("E3: M2")
r_e3nb = get_cal("E3-NB: M2")
r_u1   = u_res.iloc[1]
r_u2   = u_res.iloc[2]

labels = [
    "E0\nM0+U0\n(Split)",
    "U1\nXGB\nQuant.",
    "U2\nCQR\nIncid.",
    "M0+U3\nPois.\n(35d)",
    "M0+U7\nNB-MoM\n(35d)",
    "E3\nM2+U3\n(35d)",
    "E3-NB\nM2+U7\n(35d)",
]
all_c  = [r_e0["All_Cov(%)"],  r_u1["All_Cov(%)"],  r_u2["All_Cov(%)"],  r_m0u3["All_Cov(%)"],  r_m0u7["All_Cov(%)"],  r_e3["All_Cov(%)"],  r_e3nb["All_Cov(%)"]]
rmp_c  = [r_e0["Ramp_Cov(%)"], r_u1["Ramp_Cov(%)"], r_u2["Ramp_Cov(%)"], r_m0u3["Ramp_Cov(%)"], r_m0u7["Ramp_Cov(%)"], r_e3["Ramp_Cov(%)"], r_e3nb["Ramp_Cov(%)"]]
pk_c   = [r_e0["Peak_Cov(%)"], r_u1["Peak_Cov(%)"], r_u2["Peak_Cov(%)"], r_m0u3["Peak_Cov(%)"], r_m0u7["Peak_Cov(%)"], r_e3["Peak_Cov(%)"], r_e3nb["Peak_Cov(%)"]]
wink_v = [r_e0["Winkler_95"],  r_u1["Winkler_95"],  r_u2["Winkler_95"],  r_m0u3["Winkler_95"],  r_m0u7["Winkler_95"],  r_e3["Winkler_95"],  r_e3nb["Winkler_95"]]

# 3. 绘图 (300 DPI)
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 9.2,
    "axes.titlesize": 10.2,
    "axes.titleweight": "bold",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})
C_BLUE, C_ORANGE, C_RED, C_DARK = "#0072B2", "#E69F00", "#D55E00", "#1F2933"

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.0), gridspec_kw={"width_ratios": [1.28, 1.0]}, facecolor="white")

x = np.arange(len(labels))
w = 0.25
ax1.bar(x - w, all_c, width=w, color=C_BLUE,   edgecolor=C_DARK, lw=0.6, label="Overall Coverage (%)")
ax1.bar(x,     rmp_c, width=w, color=C_ORANGE, edgecolor=C_DARK, lw=0.6, label="Ramp-up Coverage (%)")
ax1.bar(x + w, pk_c,  width=w, color=C_RED,    edgecolor=C_DARK, lw=0.6, label="Peak Coverage (%)")
ax1.axhline(95.0, color=C_DARK, ls="--", lw=1.1, label="Nominal 95% Target")

# 高亮 U7 (index 4) 与 E3-NB (index 6) 背景框
for hi_idx in [4, 6]:
    ax1.axvspan(hi_idx - 0.43, hi_idx + 0.43, color="#E0F2FE", alpha=0.45, zorder=0)

for i in range(len(labels)):
    is_star = i in (4, 6)
    ax1.text(
        x[i] + w, pk_c[i] + 1.1, f"{pk_c[i]:.1f}%",
        ha="center", va="bottom",
        fontsize=7.3 if is_star else 6.8,
        fontweight="bold",
        color="#991B1B" if is_star else C_RED
    )
    ax1.text(
        x[i], 5.5, f"Wink:\n{wink_v[i]:.0f}",
        ha="center", va="bottom", fontsize=6.5,
        fontweight="bold" if is_star else "normal",
        bbox=dict(boxstyle="round,pad=0.18", fc="#FEF9C3" if is_star else "white", ec="#94A3B8", alpha=0.92)
    )

ax1.set_xticks(x)
ax1.set_xticklabels(labels, fontsize=7.6)
ax1.set_ylabel("Empirical Coverage (%)")
ax1.set_ylim(0, 115)
ax1.set_title("95% Coverage & Winkler_95 Under 35-Day Maturity (U0–U7 & E3-NB)", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor="#D0D7DE", fontsize=7.3)
ax1.grid(axis="y", linestyle="--", alpha=0.3)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# Panel B: 端到端实时轨道 E3-NB (M2+U7) vs E3 (M2+U3) 2022 暴发波段包络
top_city = m_df.groupby("city")["target_7d_sum"].sum().idxmax()
sub = m_df[(m_df["city"] == top_city) & (m_df["date"] >= "2022-02-15") & (m_df["date"] <= "2022-06-30")].sort_values("date")

ax2.fill_between(
    sub["date"], sub["e3nb_lo"], sub["e3nb_hi"],
    color=C_BLUE, alpha=0.22,
    label=f"E3-NB: M2 + U7 35d ({r_e3nb['Peak_Cov(%)']:.1f}% Peak)"
)
ax2.fill_between(
    sub["date"], sub["e3_lo"], sub["e3_hi"],
    color=C_ORANGE, alpha=0.30,
    label=f"E3: M2 + U3 35d ({r_e3['Peak_Cov(%)']:.1f}% Peak)"
)
ax2.plot(sub["date"], sub["target_7d_sum"], color=C_DARK, lw=1.9, label="Observed Settled 7-Day Cases")
ax2.plot(sub["date"], sub["pred_M2_DelayAware_XGB"], color=C_BLUE, lw=1.3, ls="--", label="M2 Delay-Aware Point Forecast")

ax2.set_title(f"End-to-End Real-Time Envelopes: E3-NB vs. E3 ({top_city}, 2022)", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.set_ylabel("7-Day Cumulative Confirmed Cases")
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax2.xaxis.set_major_locator(mdates.MonthLocator())
ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#D0D7DE", fontsize=7.3)
ax2.grid(True, linestyle="--", alpha=0.3)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()
out_png = fig_dir / "V2_Figure_Uncertainty_U0_U4.png"
out_pdf = fig_dir / "V2_Figure_Uncertainty_U0_U4.pdf"
fig.savefig(out_png, dpi=300)
fig.savefig(out_pdf)
plt.close(fig)
print(f"Done! Updated Figure 6 saved to:\n  {out_png.resolve()}\n  {out_pdf.resolve()}")
