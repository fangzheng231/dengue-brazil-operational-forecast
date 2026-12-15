from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Patch

warnings.filterwarnings("ignore")

# =========================================================
# 期刊级全局绘图样式配置
# =========================================================
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

# 色盲友好 Nature / Okabe-Ito 配色
C_BLUE   = "#0072B2"
C_ORANGE = "#E69F00"
C_RED    = "#D55E00"
C_GREEN  = "#009E73"
C_PURPLE = "#CC79A7"
C_GRAY   = "#666666"
C_DARK   = "#222222"

in_dir   = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
fig_dir  = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)

def save_fig(fig, stem: str):
    png_path = fig_dir / f"{stem}.png"
    pdf_path = fig_dir / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)
    print(f"  已保存: {png_path} & {pdf_path}")

# =========================================================
# Figure 2: 8 城日度发病率时序、三阶段分期与报迟累积分布
# =========================================================
print("正在生成 Figure 2 ...")
feat_df = pd.read_parquet(proc_dir / "features_master_8cities.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
events = pd.read_parquet(in_dir / "clean_confirmed_events_2010_2023.parquet")
events["lag_days"] = (pd.to_datetime(events["notif_date"]) - pd.to_datetime(events["onset_date"])).dt.days

cities_order = [
    ("130260", "Manaus (Af)"),
    ("230440", "Fortaleza (As)"),
    ("261160", "Recife (Am)"),
    ("310620", "Belo Horizonte (Cwa)"),
    ("330455", "Rio de Janeiro (Aw)"),
    ("355030", "São Paulo (Cfa)"),
    ("520870", "Goiânia (Aw)"),
    ("530010", "Brasília (Aw)"),
]

fig = plt.figure(figsize=(13, 8.2))
gs = fig.add_gridspec(3, 4, height_ratios=[1, 1, 1.05], hspace=0.42, wspace=0.25)

# Panel A: 8 城 2010-2023 7日滚动发病率 + 分期高亮
for idx, (muni6, label) in enumerate(cities_order):
    ax = fig.add_subplot(gs[idx // 4, idx % 4])
    sub = feat_df[feat_df["muni6"] == muni6].sort_values("date")
    inc_ma7 = sub["cases_ma7"] / sub["population"] * 100000.0
    ymax = max(inc_ma7.max() * 1.12, 1.0)

    ax.fill_between(sub["date"], 0, ymax, where=(sub["phase"] == "ramp_up"),
                    color=C_ORANGE, alpha=0.28, linewidth=0)
    ax.fill_between(sub["date"], 0, ymax, where=(sub["phase"] == "peak"),
                    color=C_RED, alpha=0.25, linewidth=0)
    ax.plot(sub["date"], inc_ma7, color=C_DARK, linewidth=0.75)
    ax.axvline(pd.Timestamp("2022-01-01"), color=C_BLUE, linestyle="--", linewidth=0.9)

    ax.set_title(label, fontsize=9, loc="left")
    ax.set_ylim(0, ymax)
    ax.xaxis.set_major_locator(mdates.YearLocator(4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    if idx % 4 == 0:
        ax.set_ylabel("7d MA Incidence\n(per 100k/day)", fontsize=8)
    if idx == 0:
        ax.text(-0.18, 1.16, "A", transform=ax.transAxes, fontsize=13, fontweight="bold")

legend_handles = [
    Patch(facecolor=C_ORANGE, alpha=0.35, label="Ramp-up Phase"),
    Patch(facecolor=C_RED, alpha=0.30, label="Peak Phase"),
    plt.Line2D([0], [0], color=C_BLUE, linestyle="--", lw=1.0, label="Test Split (2022–2023)"),
]
fig.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=3, frameon=False)

# Panel B (左): 0–30 天报迟直方分布与中位数/IQR
ax_b = fig.add_subplot(gs[2, 0:2])
lags_30 = events.loc[(events["lag_days"] >= 0) & (events["lag_days"] <= 30), "lag_days"].values
bins = np.arange(-0.5, 31.5, 1.0)
ax_b.hist(lags_30, bins=bins, density=True, color=C_BLUE, alpha=0.75, edgecolor="white", linewidth=0.4)
med_lag = np.median(events["lag_days"])
q25_lag, q75_lag, p90_lag = np.quantile(events["lag_days"], [0.25, 0.75, 0.90])
ax_b.axvline(med_lag, color=C_RED, linestyle="-", lw=1.4, label=f"Median = {med_lag:.0f} d (IQR {q25_lag:.0f}–{q75_lag:.0f} d)")
ax_b.axvline(p90_lag, color=C_ORANGE, linestyle="--", lw=1.3, label=f"90th Percentile = {p90_lag:.0f} d")
ax_b.set_xlim(-0.5, 30.5)
ax_b.set_xlabel("Reporting Delay: Notification Date − Symptom Onset Date (days)")
ax_b.set_ylabel("Density")
ax_b.set_title("Reporting Delay Distribution (0–30 Days, n = 1,635,729)", loc="left")
ax_b.legend(frameon=False, loc="upper right")
ax_b.text(-0.11, 1.08, "B", transform=ax_b.transAxes, fontsize=13, fontweight="bold")

# Panel C (右): 各城市实时上报完整度 ECDF 曲线（0–21 天）
ax_c = fig.add_subplot(gs[2, 2:4])
days_grid = np.arange(0, 22)
cmap = plt.cm.tab10(np.linspace(0, 0.85, len(cities_order)))
for (muni6, label), col in zip(cities_order, cmap):
    city_lags = events.loc[events["muni6"] == muni6, "lag_days"].values
    ecdf = [(city_lags <= d).mean() * 100.0 for d in days_grid]
    ax_c.plot(days_grid, ecdf, lw=1.2, alpha=0.75, color=col, label=label.split(" (")[0])

overall_ecdf = [(events["lag_days"].values <= d).mean() * 100.0 for d in days_grid]
ax_c.plot(days_grid, overall_ecdf, lw=2.3, color=C_DARK, linestyle="-", label="All 8 Cities")
for d_mark in [0, 3, 7]:
    val = overall_ecdf[d_mark]
    ax_c.scatter([d_mark], [val], color=C_RED, s=28, zorder=5)
    ax_c.annotate(f"d={d_mark}: {val:.1f}%", xy=(d_mark, val), xytext=(d_mark + 0.8, val - 9 if d_mark == 7 else val + 4),
                  fontsize=7.5, fontweight="bold", color=C_RED)

ax_c.set_xlim(0, 21)
ax_c.set_ylim(0, 103)
ax_c.set_xlabel("Elapsed Days Since Symptom Onset")
ax_c.set_ylabel("Cumulative Reported Cases (%)")
ax_c.set_title("Real-Time Reporting Completeness by City", loc="left")
ax_c.legend(frameon=False, ncol=2, fontsize=7, loc="lower right")
ax_c.text(-0.11, 1.08, "C", transform=ax_c.transAxes, fontsize=13, fontweight="bold")

save_fig(fig, "Figure2_epidemiology_and_delay")

# =========================================================
# Figure 3: 提前期衰减曲线 (t+1..t+7) 与高峰期 95% 共形区间轨迹
# =========================================================
print("正在生成 Figure 3 ...")
h_df = pd.read_csv(rep_dir / "step9_horizon_h1_h7.csv")
pred_main = pd.read_parquet(proc_dir / "test_predictions_main.parquet")
pred_main["date"] = pd.to_datetime(pred_main["date"])

# 选取 2022–2023 测试集累计病例最高的 2 个代表城市（通常为 Brasília 与 Goiânia）
top2_cities = (
    pred_main.groupby(["muni6", "city"])["target_7d_sum"]
    .max().sort_values(ascending=False).head(2).index.tolist()
)

fig = plt.figure(figsize=(12.5, 7.6))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.15], hspace=0.35, wspace=0.25)

# Panel A: Overall t+1..t+7 衰减
ax1 = fig.add_subplot(gs[0, 0])
x_h = np.arange(1, 8)
ax1.plot(x_h, h_df["Persist_WAPE"], marker="s", lw=1.8, ls="--", color=C_GRAY, label="Persistence (7d MA)")
ax1.plot(x_h, h_df["XGB_A_WAPE"],   marker="o", lw=1.8, color=C_BLUE, label="XGB Model A (Endogenous)")
ax1.plot(x_h, h_df["XGB_B_WAPE"],   marker="^", lw=2.0, color=C_RED,  label="XGB Model B (+ Weather)")
ax1.set_xticks(x_h)
ax1.set_xticklabels([f"t+{i}" for i in x_h])
ax1.set_xlabel("Forecast Horizon (Days Ahead)")
ax1.set_ylabel("WAPE (%)")
ax1.set_title("Daily Horizon Decay — Overall Test Set (2022–2023)", loc="left")
ax1.legend(frameon=False, loc="upper left")
ax1.text(-0.12, 1.07, "A", transform=ax1.transAxes, fontsize=13, fontweight="bold")

# Panel B: Ramp-up 与 Peak 期 t+1..t+7 气象增量对照
ax2 = fig.add_subplot(gs[0, 1])
ax2.plot(x_h, h_df["Ramp_A"], marker="o", lw=1.6, ls="--", color=C_ORANGE, label="Ramp-up: Model A")
ax2.plot(x_h, h_df["Ramp_B"], marker="^", lw=2.0, ls="-",  color=C_RED,    label="Ramp-up: Model B (+ Weather)")
ax2.plot(x_h, h_df["Peak_A"], marker="s", lw=1.6, ls="--", color="#56B4E9", label="Peak: Model A")
ax2.plot(x_h, h_df["Peak_B"], marker="d", lw=2.0, ls="-",  color=C_BLUE,   label="Peak: Model B (+ Weather)")
ax2.set_xticks(x_h)
ax2.set_xticklabels([f"t+{i}" for i in x_h])
ax2.set_xlabel("Forecast Horizon (Days Ahead)")
ax2.set_ylabel("WAPE (%)")
ax2.set_title("Daily Horizon Decay — Ramp-up vs Peak Phases", loc="left")
ax2.legend(frameon=False, loc="upper left", ncol=2, fontsize=7.5)
ax2.text(-0.12, 1.07, "B", transform=ax2.transAxes, fontsize=13, fontweight="bold")

# Panel C & D: 2 个代表城市 2022–2023 7天累计预测 + 95% 共形区间
for idx, (muni6, cname) in enumerate(top2_cities):
    ax = fig.add_subplot(gs[1, idx])
    sub = pred_main[pred_main["muni6"] == muni6].sort_values("date")
    ymax = max(sub["pi95_high"].max(), sub["target_7d_sum"].max()) * 1.08

    ax.fill_between(sub["date"], 0, ymax, where=(sub["phase"] == "peak"),
                    color=C_RED, alpha=0.10, linewidth=0, label="Peak Phase" if idx == 0 else None)
    ax.fill_between(sub["date"], sub["pi95_low"], sub["pi95_high"],
                    color=C_BLUE, alpha=0.20, label="95% Conformal PI")
    ax.plot(sub["date"], sub["target_7d_sum"], color=C_DARK, lw=1.3, label="Observed 7d Cases")
    ax.plot(sub["date"], sub["pred_XGB_ModelB"], color=C_BLUE, lw=1.2, ls="--", label="XGB Model B Forecast")

    cov_c = ((sub["target_7d_sum"] >= sub["pi95_low"]) & (sub["target_7d_sum"] <= sub["pi95_high"])).mean() * 100
    wape_c = np.abs(sub["target_7d_sum"] - sub["pred_XGB_ModelB"]).sum() / sub["target_7d_sum"].sum() * 100
    ax.set_title(f"{cname} (WAPE = {wape_c:.1f}%, 95% PI Cov = {cov_c:.1f}%)", loc="left")
    ax.set_ylim(0, ymax)
    ax.set_ylabel("7-Day Cumulative Cases")
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.legend(frameon=False, loc="upper right", fontsize=7.5)
    ax.text(-0.12, 1.06, "C" if idx == 0 else "D", transform=ax.transAxes, fontsize=13, fontweight="bold")

save_fig(fig, "Figure3_horizon_and_trajectory")

# =========================================================
# Figure 4: SHAP 特征组转移、多尺度气象排序与非线性依赖曲线
# =========================================================
print("正在生成 Figure 4 ...")
shap_phase = pd.read_csv(rep_dir / "step9_shap_by_phase.csv")
shap_glob  = pd.read_csv(rep_dir / "step9_shap_global.csv")
shap_det   = pd.read_parquet(proc_dir / "shap_xgb_modelB_test.parquet")

fig = plt.figure(figsize=(12.8, 8.2))
gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.28)

# Panel A: 特征组 SHAP 占比对比（Week 1 分期 vs Week 2）
ax1 = fig.add_subplot(gs[0, 0])
scopes_show = ["Week1_All", "Week1_Baseline", "Week1_Ramp_up", "Week1_Peak", "Week2_All"]
labels_show = ["W1 All", "W1 Base", "W1 Ramp", "W1 Peak", "W2 All"]
sp = shap_phase.set_index("Scope").loc[scopes_show]

x_pos = np.arange(len(scopes_show))
w_s = sp["Weather_Short_1_7d"].values
w_m = sp["Weather_Mid_8_14d"].values
w_l = sp["Weather_Long_15_28d"].values
cal = sp["Calendar_Seasonality"].values

ax1.bar(x_pos, w_s, width=0.55, color=C_ORANGE, label="Weather Short (1–7d)")
ax1.bar(x_pos, w_m, width=0.55, bottom=w_s, color=C_GREEN, label="Weather Mid (8–14d)")
ax1.bar(x_pos, w_l, width=0.55, bottom=w_s + w_m, color=C_BLUE, label="Weather Long (15–28d)")
ax1.bar(x_pos, cal, width=0.55, bottom=w_s + w_m + w_l, color="#BDBDBD", alpha=0.85, label="Calendar / Seasonality")

for i, tot_w in enumerate(sp["Weather_Total(%)"].values):
    ax1.text(i, tot_w + 0.2, f"W:{tot_w:.1f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_DARK)

ax1.set_xticks(x_pos)
ax1.set_xticklabels(labels_show)
ax1.set_ylabel("Share of Total |SHAP| (%)")
ax1.set_ylim(0, (sp["Weather_Total(%)"] + sp["Calendar_Seasonality"]).max() * 1.22)
ax1.set_title("Non-Endogenous SHAP Share: Week 1 Phases vs Week 2", loc="left")
ax1.legend(frameon=False, loc="upper left", fontsize=7.5)
ax1.text(-0.13, 1.07, "A", transform=ax1.transAxes, fontsize=13, fontweight="bold")

# Panel B: 气象特征内部贡献 Top 10（Week 1 vs Week 2 并排水平柱状图）
ax2 = fig.add_subplot(gs[0, 1])
weather_names = [
    "tmean_w1_7", "tmax_w1_7", "tmin_w1_7", "dtr_w1_7", "humidity_w1_7", "precip_sum_w1_7",
    "tmean_w8_14", "tmax_w8_14", "tmin_w8_14", "humidity_w8_14", "precip_sum_w8_14",
    "tmean_w15_28", "humidity_w15_28", "precip_sum_w15_28",
]
w_sub = shap_glob[shap_glob["Feature"].isin(weather_names)].copy()
w_sub["max_share"] = w_sub[["Share_W1(%)", "Share_W2(%)"]].max(axis=1)
w_sub = w_sub.sort_values("Share_W2(%)", ascending=True).tail(10)

y_pos = np.arange(len(w_sub))
h_bar = 0.36
ax2.barh(y_pos - h_bar/2, w_sub["Share_W1(%)"], height=h_bar, color=C_ORANGE, label="Week 1 (t+1..t+7)")
ax2.barh(y_pos + h_bar/2, w_sub["Share_W2(%)"], height=h_bar, color=C_BLUE,   label="Week 2 (t+8..t+14)")
ax2.set_yticks(y_pos)
ax2.set_yticklabels(w_sub["Feature"])
ax2.set_xlabel("Share of Total Model |SHAP| (%)")
ax2.set_title("Multi-Scale Weather Feature Shift (Week 1 vs Week 2)", loc="left")
ax2.legend(frameon=False, loc="lower right")
ax2.text(-0.22, 1.07, "B", transform=ax2.transAxes, fontsize=13, fontweight="bold")

# Panel C & D: 非线性 SHAP 依赖曲线（tmean_w1_7 与 precip_sum_w15_28）
def plot_shap_dep(ax, df_s, feat, xlabel, title, panel_letter, clip_q=0.99):
    x = df_s[feat].values
    y = df_s[f"shap_{feat}"].values
    hi = np.quantile(x, clip_q)
    lo = np.quantile(x, 0.01)
    mask = (x >= lo) & (x <= hi)
    xm, ym = x[mask], y[mask]
    ph = df_s["phase"].values[mask]

    # 按分期着色散点（降采样避免 PDF 过大）
    rng = np.random.default_rng(42)
    idx_sample = rng.choice(len(xm), size=min(2500, len(xm)), replace=False)
    colors = np.where(ph[idx_sample] == "peak", C_RED, np.where(ph[idx_sample] == "ramp_up", C_ORANGE, "#999999"))
    ax.scatter(xm[idx_sample], ym[idx_sample], c=colors, s=8, alpha=0.35, edgecolors="none")

    # 分箱平滑均值曲线
    q_bins = np.unique(np.quantile(xm, np.linspace(0, 1, 16)))
    if len(q_bins) >= 4:
        bin_idx = np.digitize(xm, q_bins[1:-1])
        bx, by = [], []
        for b in range(len(q_bins) - 1):
            mb = bin_idx == b
            if mb.sum() >= 15:
                bx.append(np.mean(xm[mb]))
                by.append(np.mean(ym[mb]))
        ax.plot(bx, by, color=C_DARK, lw=2.0, label="Binned Mean Trend")

    ax.axhline(0, color=C_GRAY, lw=0.9, ls="--")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("SHAP Value (Log-Count Space)")
    ax.set_title(title, loc="left")
    ax.text(-0.13, 1.07, panel_letter, transform=ax.transAxes, fontsize=13, fontweight="bold")

ax3 = fig.add_subplot(gs[1, 0])
plot_shap_dep(ax3, shap_det, "tmean_w1_7",
              "7-Day Mean Temperature (°C, t-6..t)",
              "Nonlinear Response: Short-Term Temperature (tmean_w1_7)", "C")

ax4 = fig.add_subplot(gs[1, 1])
plot_shap_dep(ax4, shap_det, "precip_sum_w15_28",
              "14-Day Cumulative Precipitation (mm, lag 15–28d)",
              "Nonlinear Response: Lagged Precipitation (precip_sum_w15_28)", "D")

dep_legend = [
    plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="#999999", markersize=5, label="Baseline"),
    plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=C_ORANGE, markersize=5, label="Ramp-up"),
    plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=C_RED, markersize=5, label="Peak"),
    plt.Line2D([0], [0], color=C_DARK, lw=2.0, label="Binned Mean"),
]
ax3.legend(handles=dep_legend, frameon=False, loc="upper left", fontsize=7.5, ncol=2)

save_fig(fig, "Figure4_shap_interpretability")

# =========================================================
# Figure 5: 双轨右截断报迟对比、暴发轨迹演示与敏感性分析
# =========================================================
print("正在生成 Figure 5 ...")
rt_res   = pd.read_csv(rep_dir / "step10_right_truncation_results.csv").set_index("Setting_Model")
rt_pred  = pd.read_parquet(proc_dir / "test_predictions_right_truncation.parquet")
rt_pred["date"] = pd.to_datetime(rt_pred["date"])
lab_sens = pd.read_csv(rep_dir / "step10_sensitivity_lab.csv").set_index("Model")
q85_sens = pd.read_csv(rep_dir / "step10_sensitivity_q85.csv")

fig = plt.figure(figsize=(13.2, 8.0))
gs = fig.add_gridspec(2, 2, height_ratios=[1.05, 1.0], hspace=0.38, wspace=0.25)

# Panel A: 双轨右截断 WAPE 柱状图（Overall / Ramp-up / Peak）
ax1 = fig.add_subplot(gs[0, 0])
models_rt = [
    ("Ideal_XGB_A",              "Ideal\nXGB-A",       "#9ECAE1"),
    ("Ideal_XGB_B",              "Ideal\nXGB-B",       C_BLUE),
    ("Persistence7d_RightTrunc", "RT\nPersist",        C_GRAY),
    ("NaiveDeploy_XGB_B",        "Naive\nXGB-B",       C_RED),
    ("DelayAware_XGB_A",         "DelayAware\nXGB-A",  "#A1D99B"),
    ("DelayAware_XGB_B",         "DelayAware\nXGB-B",  C_GREEN),
]
x = np.arange(len(models_rt))
w = 0.25
v_all  = [rt_res.loc[k, "All_WAPE(%)"]  for k, _, _ in models_rt]
v_ramp = [rt_res.loc[k, "Ramp_WAPE(%)"] for k, _, _ in models_rt]
v_peak = [rt_res.loc[k, "Peak_WAPE(%)"] for k, _, _ in models_rt]

b1 = ax1.bar(x - w, v_all,  width=w, color=C_BLUE,   label="Overall")
b2 = ax1.bar(x,     v_ramp, width=w, color=C_ORANGE, label="Ramp-up")
b3 = ax1.bar(x + w, v_peak, width=w, color=C_RED,    label="Peak")

for bars in [b1, b3]:
    for bar in bars:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 1.0, f"{h:.1f}", ha="center", va="bottom", fontsize=6.8)

ax1.set_xticks(x)
ax1.set_xticklabels([lbl for _, lbl, _ in models_rt], fontsize=7.8)
ax1.set_ylabel("WAPE (%)")
ax1.set_ylim(0, 88)
ax1.set_title("Right-Truncated Reporting Delay: Performance Cliff & Recovery", loc="left")
ax1.legend(frameon=False, loc="upper left", ncol=3)
ax1.text(-0.11, 1.07, "A", transform=ax1.transAxes, fontsize=13, fontweight="bold")

# Panel B: 真实暴发峰（以 2022–2023 峰值最高城市的 2022 流行季为例）三轨预测轨迹直观对照
ax2 = fig.add_subplot(gs[0, 1])
peak_city_code = rt_pred.groupby("muni6")["target_7d_sum"].max().idxmax()
sub_c = rt_pred[(rt_pred["muni6"] == peak_city_code) & (rt_pred["date"] >= "2022-01-01") & (rt_pred["date"] <= "2022-09-01")].sort_values("date")
city_title = sub_c["city"].iloc[0]

ax2.plot(sub_c["date"], sub_c["target_7d_sum"],         color=C_DARK,  lw=1.8, label="Observed (Settled)")
ax2.plot(sub_c["date"], sub_c["pred_Ideal_XGB_B"],      color=C_BLUE,  lw=1.4, ls="--", label="Ideal XGB-B")
ax2.plot(sub_c["date"], sub_c["pred_DelayAware_XGB_B"], color=C_GREEN, lw=1.6, label="Delay-aware XGB-B")
ax2.plot(sub_c["date"], sub_c["pred_NaiveDeploy_XGB_B"],color=C_RED,   lw=1.4, ls=":",  label="Naive Deployment XGB-B")

ax2.set_title(f"Outbreak Trajectory under Reporting Delay ({city_title}, 2022 Wave)", loc="left")
ax2.set_ylabel("7-Day Cumulative Cases")
ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
ax2.legend(frameon=False, loc="upper right", fontsize=7.5)
ax2.text(-0.11, 1.07, "B", transform=ax2.transAxes, fontsize=13, fontweight="bold")

# Panel C: 敏感性分析 2a — 仅实验室确诊 (CRITERIO=1)
ax3 = fig.add_subplot(gs[1, 0])
lab_cats = ["All_WAPE(%)", "Ramp_WAPE(%)", "Peak_WAPE(%)"]
lab_x = np.arange(3)
ax3.bar(lab_x - w, [lab_sens.loc["Lab_Persistence7d", c] for c in lab_cats], width=w, color=C_GRAY, label="Persistence (Lab)")
ax3.bar(lab_x,     [lab_sens.loc["Lab_XGB_ModelA", c]    for c in lab_cats], width=w, color=C_BLUE, label="XGB Model A (Lab)")
ax3.bar(lab_x + w, [lab_sens.loc["Lab_XGB_ModelB", c]    for c in lab_cats], width=w, color=C_RED,  label="XGB Model B (Lab)")
for idx_m, mkey in enumerate(["Lab_Persistence7d", "Lab_XGB_ModelA", "Lab_XGB_ModelB"]):
    offs = (idx_m - 1) * w
    for j, c in enumerate(lab_cats):
        val = lab_sens.loc[mkey, c]
        ax3.text(j + offs, val + 0.35, f"{val:.1f}", ha="center", va="bottom", fontsize=7.5)

ax3.set_xticks(lab_x)
ax3.set_xticklabels(["Overall", "Ramp-up", "Peak"])
ax3.set_ylabel("WAPE (%)")
ax3.set_ylim(0, 23.5)
ax3.set_title("Sensitivity 2a: Laboratory-Confirmed Cases Only (CRITERIO = 1)", loc="left")
ax3.legend(frameon=False, loc="upper right")
ax3.text(-0.11, 1.07, "C", transform=ax3.transAxes, fontsize=13, fontweight="bold")

# Panel D: 敏感性分析 2b — 高峰阈值 Q90 vs Q85 稳健性
ax4 = fig.add_subplot(gs[1, 1])
q_labels = ["Q90\nRamp-up", "Q90\nPeak", "Q85\nRamp-up", "Q85\nPeak"]
q_x = np.arange(4)
ax4.bar(q_x - w, q85_sens["Persist_WAPE"].values, width=w, color=C_GRAY, label="Persistence")
ax4.bar(q_x,     q85_sens["XGB_A_WAPE"].values,   width=w, color=C_BLUE, label="XGB Model A")
ax4.bar(q_x + w, q85_sens["XGB_B_WAPE"].values,   width=w, color=C_RED,  label="XGB Model B")
for j in range(4):
    for offs, col_k in [(-w, "Persist_WAPE"), (0, "XGB_A_WAPE"), (w, "XGB_B_WAPE")]:
        val = q85_sens.loc[j, col_k]
        ax4.text(j + offs, val + 0.35, f"{val:.1f}", ha="center", va="bottom", fontsize=7.2)

ax4.set_xticks(q_x)
ax4.set_xticklabels(q_labels)
ax4.set_ylabel("WAPE (%)")
ax4.set_ylim(0, 24.5)
ax4.set_title("Sensitivity 2b: Epidemic Phase Threshold Robustness (Q90 vs Q85)", loc="left")
ax4.legend(frameon=False, loc="upper right")
ax4.text(-0.11, 1.07, "D", transform=ax4.transAxes, fontsize=13, fontweight="bold")

save_fig(fig, "Figure5_right_truncation_and_sensitivity")
print("\n全部期刊级图表已生成至 outputs/figures/ 目录！")
