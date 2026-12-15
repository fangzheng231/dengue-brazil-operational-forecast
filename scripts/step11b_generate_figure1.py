from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "font.size": 8.5,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

# 色盲友好 Okabe-Ito 配色（与 Figure 2-5 保持完全一致）
C_BLUE       = "#0072B2"
C_BLUE_BG    = "#EAF3FA"
C_ORANGE     = "#E69F00"
C_ORANGE_BG  = "#FEF5E5"
C_RED        = "#D55E00"
C_RED_BG     = "#FCECE6"
C_GREEN      = "#009E73"
C_GREEN_BG   = "#E6F6F0"
C_PURPLE     = "#CC79A7"
C_PURPLE_BG  = "#F9EDF3"
C_GRAY       = "#555555"
C_GRAY_BG    = "#F4F5F7"
C_DARK       = "#1F2933"

fig_dir = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)

def draw_box(ax, x, y, w, h, title, body="", fc="#FFFFFF", ec=C_DARK,
             title_color=C_DARK, lw=1.1, title_fs=8.5, body_fs=7.4, align="center"):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.35,rounding_size=1.2",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2
    )
    ax.add_patch(box)
    if body:
        tx = x + w / 2 if align == "center" else x + 1.4
        ha = "center" if align == "center" else "left"
        ax.text(tx, y + h - 2.2, title, ha=ha, va="top",
                fontsize=title_fs, fontweight="bold", color=title_color, zorder=3)
        ax.text(tx, y + h - 6.2, body, ha=ha, va="top",
                fontsize=body_fs, color=C_DARK, linespacing=1.32, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_fs, fontweight="bold", color=title_color, zorder=3)

def draw_arrow(ax, x1, y1, x2, y2, color=C_GRAY, lw=1.2, ls="-", rad=0.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=5,head_width=3",
        connectionstyle=f"arc3,rad={rad}",
        color=color, linewidth=lw, linestyle=ls, zorder=4
    )
    ax.add_patch(arr)

# =========================================================
# 构建 14 x 9.6 英寸画布（3 个独立面板）
# =========================================================
fig = plt.figure(figsize=(14.2, 9.6), facecolor="white")
gs = fig.add_gridspec(2, 2, height_ratios=[1.12, 1.0], width_ratios=[1.02, 1.08],
                      hspace=0.14, wspace=0.08)

# ---------------------------------------------------------
# PANEL A: 多源数据治理、2014 编码映射、8 城面板与防泄漏特征工程
# ---------------------------------------------------------
axA = fig.add_subplot(gs[0, :])
axA.set_xlim(0, 100)
axA.set_ylim(0, 52)
axA.axis("off")

axA.text(0.2, 50.5, "A", fontsize=14, fontweight="bold", color=C_DARK, va="top")
axA.text(2.4, 50.3, "Multi-Source Data Alignment, 2014 SINAN Coding Harmonization & Anti-Leakage Feature Engineering",
         fontsize=10.5, fontweight="bold", color=C_DARK, va="top")

# 左侧三源输入
draw_box(
    axA, 0.8, 25.0, 25.5, 21.5,
    "1. SINAN Dengue Surveillance (2010–2023)",
    "• Raw 8-city records: n = 2,188,237\n"
    "• 2014 WHO/SINAN Coding Harmonization:\n"
    "   2010–2013: CLASSI_FIN ∈ {1, 2, 3, 4}\n"
    "   2014–2023: CLASSI_FIN ∈ {10, 11, 12}\n"
    "• Excl. inconclusive/invalid (552,355), out-of-range (8),\n"
    "   & negative lag (145) → Final: 1,635,729 (38.9% lab)",
    fc=C_BLUE_BG, ec=C_BLUE, title_color=C_BLUE, body_fs=7.1, align="left"
)

draw_box(
    axA, 0.8, 12.2, 25.5, 10.6,
    "2. ERA5-Land & ERA5 Daily Meteorology",
    "• 2009-12 to 2023-12 (31-day buffer; 0% missing)\n"
    "• ERA5-Land (0.1°): Tmean, Tmax, Tmin, RH (land-only)\n"
    "• ERA5 (0.25°): Daily cumulative precipitation",
    fc=C_GREEN_BG, ec=C_GREEN, title_color=C_GREEN, body_fs=7.1, align="left"
)

draw_box(
    axA, 0.8, 1.0, 25.5, 9.2,
    "3. IBGE Official Municipal Population",
    "• 2010 & 2022 Censuses + 2011–2021/2024 Estimates\n"
    "• Centered log-offset: log(Pop × r_train) for count models",
    fc=C_GRAY_BG, ec=C_GRAY, title_color=C_DARK, body_fs=7.1, align="left"
)

# 中间：8 城跨气候带对齐面板
draw_box(
    axA, 30.2, 11.5, 22.8, 35.0,
    "8-City Cross-Climate Daily Panel",
    "Aligned by 6-digit IBGE code × Date\n"
    "Full grid: 8 cities × 5,113 d = 40,904 rows\n"
    "Modeling matrix: 40,624 rows (after 28d lag)\n\n"
    "Representative Köppen Climate Cohort:\n"
    "• Tropical Rainforest/Monsoon:\n"
    "   Manaus (Af), Recife (Am)\n"
    "• Tropical Savanna / Dry-Summer:\n"
    "   Fortaleza (As), Rio (Aw),\n"
    "   Goiânia (Aw), Brasília (Aw)\n"
    "• Humid Subtropical:\n"
    "   Belo Horizonte (Cwa), São Paulo (Cfa)",
    fc="#FFFFFF", ec=C_DARK, lw=1.3, body_fs=7.2, align="left"
)

# 底部小框：事件级延迟库分支提示
draw_box(
    axA, 30.2, 1.0, 22.8, 8.2,
    "Event-Level Delay Archive (1.64M)",
    "Retains (DT_SIN_PRI, DT_NOTIFIC, CRITERIO)\n→ Feeds Panel C Right-Truncation & Lab Sens.",
    fc=C_RED_BG, ec=C_RED, title_color=C_RED, body_fs=7.0, align="left"
)

# 右侧：特征工程（Model A vs Model B）与无泄漏分期冻结
draw_box(
    axA, 57.0, 29.8, 22.5, 16.7,
    "Model A: Endogenous + Calendar",
    "• Strictly causal features (≤ origin t)\n"
    "• Incidence/100k lags: 0, 1, 3, 7, 14, 21, 28d\n"
    "• Rolling 7/14/28d mean, 7d SD & growth\n"
    "• Weekday, month, sin/cos DOY + City FE",
    fc=C_BLUE_BG, ec=C_BLUE, title_color=C_BLUE, body_fs=7.1, align="left"
)

draw_box(
    axA, 57.0, 14.5, 22.5, 13.3,
    "Model B: + Multi-Scale Weather",
    "• Short (1–7d): Tmean/max/min, DTR, RH, Rain\n"
    "• Mid (8–14d): Tmean/max/min, RH, Rain\n"
    "• Long (15–28d): Tmean, RH, Rain (14 vars)\n"
    "• Captures Aedes larval & EIP lag cycles",
    fc=C_GREEN_BG, ec=C_GREEN, title_color=C_GREEN, body_fs=7.1, align="left"
)

draw_box(
    axA, 57.0, 1.0, 22.5, 11.4,
    "Leakage-Free Epidemic Staging",
    "Thresholds frozen strictly on 2010–2020:\n"
    "• Peak: 7d MA ≥ Q90 (Sens.: Q85)\n"
    "• Ramp-up: Q75 ≤ 7d MA < Q90 & growth >15%\n"
    "• Baseline: all remaining days",
    fc=C_ORANGE_BG, ec=C_ORANGE, title_color="#B37400", body_fs=7.0, align="left"
)

# 最右侧：模型族与多目标
draw_box(
    axA, 82.8, 10.0, 16.4, 36.5,
    "Count Models & Targets",
    "Model Families:\n"
    "• Persistence (7d) & Seasonal\n"
    "• Log-linear Poisson GLM\n"
    "• Random Forest (Rate)\n"
    "• LightGBM (Poisson+Offset)\n"
    "• XGBoost (Poisson+Offset)\n"
    "• Global Panel vs Local City\n\n"
    "Forecast Targets:\n"
    "• Primary: Week 1 (t+1..t+7)\n"
    "• Daily Decay: t+1 to t+7\n"
    "• Extended: Week 2 (t+8..t+14)",
    fc=C_GRAY_BG, ec=C_DARK, lw=1.2, body_fs=7.1, align="left"
)

# Panel A 箭头连接
draw_arrow(axA, 26.6, 36.0, 29.8, 36.0, color=C_BLUE)
draw_arrow(axA, 26.6, 17.5, 29.8, 22.0, color=C_GREEN)
draw_arrow(axA, 26.6, 5.6,  29.8, 16.0, color=C_GRAY)
draw_arrow(axA, 26.6, 28.0, 29.8, 5.2,  color=C_RED, ls="--", rad=0.12)

draw_arrow(axA, 53.4, 38.0, 56.6, 38.0, color=C_BLUE)
draw_arrow(axA, 53.4, 21.5, 56.6, 21.5, color=C_GREEN)
draw_arrow(axA, 53.4, 14.0, 56.6, 7.0,  color=C_ORANGE)

draw_arrow(axA, 79.9, 38.0, 82.4, 34.0, color=C_BLUE)
draw_arrow(axA, 79.9, 21.5, 82.4, 24.0, color=C_GREEN)
draw_arrow(axA, 79.9, 7.0,  82.4, 15.0, color=C_ORANGE, ls="--")

# ---------------------------------------------------------
# PANEL B (左下): 2017–2021 滚动时间原点验证与 2022–2023 独立测试
# ---------------------------------------------------------
axB = fig.add_subplot(gs[1, 0])
axB.set_xlim(2009.3, 2024.4)
axB.set_ylim(0, 10.6)
axB.axis("off")

axB.text(2009.4, 10.4, "B", fontsize=14, fontweight="bold", color=C_DARK, va="top")
axB.text(2010.1, 10.3, "Anti-Leakage Temporal Validation (2017–2021 Rolling-Origin CV)",
         fontsize=10.0, fontweight="bold", color=C_DARK, va="top")

# COVID-19 阴影带 (2020-2021)
covid_rect = Rectangle((2020.0, 1.5), 2.0, 7.4, facecolor=C_PURPLE_BG, edgecolor="none", alpha=0.85, zorder=0)
axB.add_patch(covid_rect)
axB.text(2021.0, 9.05, "COVID-19 Dip\n(2020–2021)", ha="center", va="bottom",
         fontsize=6.8, color="#8A3B6A", fontweight="bold")

# 阶段阈值冻结竖线 (2020 年末)
axB.plot([2021.0, 2021.0], [1.4, 8.9], color=C_ORANGE, ls="--", lw=1.2, zorder=3)
axB.text(2015.4, 9.1, "Phase Thresholds Frozen (2010–2020)", ha="center", va="bottom",
         fontsize=7.2, color="#B37400", fontweight="bold")

# 绘制 5 折滚动验证 + 最终全量测试
folds = [
    ("Fold 1 (Val 2017)", 2010, 2017, 2018, "val"),
    ("Fold 2 (Val 2018)", 2010, 2018, 2019, "val"),
    ("Fold 3 (Val 2019)", 2010, 2019, 2020, "val"),
    ("Fold 4 (Val 2020)", 2010, 2020, 2021, "val"),
    ("Fold 5 (Val 2021)", 2010, 2021, 2022, "val"),
    ("Final Holdout Test", 2010, 2022, 2024, "test"),
]

y_positions = [7.9, 6.8, 5.7, 4.6, 3.5, 2.0]
bar_h = 0.72

for (lbl, s_yr, split_yr, e_yr, kind), yp in zip(folds, y_positions):
    # 训练集条
    axB.add_patch(Rectangle((s_yr, yp), split_yr - s_yr, bar_h,
                            facecolor=C_BLUE, alpha=0.82, edgecolor="white", lw=0.8, zorder=2))
    # 验证/测试集条
    fc_eval = C_ORANGE if kind == "val" else C_RED
    axB.add_patch(Rectangle((split_yr, yp), e_yr - split_yr, bar_h,
                            facecolor=fc_eval, alpha=0.90, edgecolor="white", lw=0.8, zorder=2))
    axB.text(s_yr + 0.25, yp + bar_h / 2, lbl, va="center", ha="left",
             fontsize=7.3, color="white", fontweight="bold", zorder=3)
    eval_txt = str(split_yr) if kind == "val" else "2022–2023 Test"
    axB.text((split_yr + e_yr) / 2, yp + bar_h / 2, eval_txt, va="center", ha="center",
             fontsize=7.0, color="white", fontweight="bold", zorder=3)

# 分隔虚线区分 CV 与 Final Test
axB.plot([2009.8, 2024.1], [3.05, 3.05], color=C_GRAY, ls=":", lw=1.0)

# 年份刻度轴
axB.plot([2010, 2024], [1.45, 1.45], color=C_DARK, lw=0.9)
for yr in range(2010, 2025, 2):
    axB.plot([yr, yr], [1.32, 1.45], color=C_DARK, lw=0.9)
    axB.text(yr, 1.18, str(yr), ha="center", va="top", fontsize=7.5, color=C_DARK)

# 底部图例与说明框
axB.add_patch(Rectangle((2009.8, 0.15), 14.3, 0.78, facecolor=C_GRAY_BG, edgecolor=C_GRAY, lw=0.7))
axB.text(2016.95, 0.54,
         "Rolling CV (2017–2021) selects hyperparameters & calibrates 95% Conformal PI; "
         "2022–2023 Test (5,784 city-days: 411 Ramp-up, 691 Peak) stays strictly locked.",
         ha="center", va="center", fontsize=6.9, color=C_DARK)

# ---------------------------------------------------------
# PANEL C (右下): 双轨右截断报迟架构与评估解释体系
# ---------------------------------------------------------
axC = fig.add_subplot(gs[1, 1])
axC.set_xlim(0, 100)
axC.set_ylim(0, 52)
axC.axis("off")

axC.text(0.5, 50.8, "C", fontsize=14, fontweight="bold", color=C_DARK, va="top")
axC.text(4.0, 50.6, "Dual-Track Right-Truncated Reporting Delay & Evaluation Suite",
         fontsize=10.0, fontweight="bold", color=C_DARK, va="top")

# 顶部：右截断机制说明
draw_box(
    axC, 1.0, 38.2, 98.0, 9.2,
    "Real-Time Right-Truncation Filter at Origin t  (Keep only cases with DT_NOTIFIC ≤ t)",
    "Median reporting delay = 3.0 days (IQR 1–6 d)  |  Observed completeness:  Lag 0d = 12.1%,  Lag 3d = 57.6%,  Lag 7d = 84.6%\n"
    "Weather features remain near real-time (0-day delay) → tests whether meteorology stabilizes forecasts when case counts are truncated.",
    fc=C_RED_BG, ec=C_RED, title_color=C_RED, body_fs=7.1, align="left"
)

# 三条对照轨道（中层）
draw_box(
    axC, 1.0, 16.5, 30.5, 18.2,
    "Track 1: Ideal Settled",
    "Train: Settled features\n"
    "Test:  Settled features\n"
    "───────────────────\n"
    "Retrospective upper bound\n"
    "XGB-B WAPE: 14.24%\n"
    "(Ramp: 13.14%, Peak: 12.51%)",
    fc=C_BLUE_BG, ec=C_BLUE, title_color=C_BLUE, body_fs=7.1, align="left"
)

draw_box(
    axC, 34.7, 16.5, 30.5, 18.2,
    "Track 2a: Naive Deploy",
    "Train: Settled features\n"
    "Test:  Right-truncated\n"
    "───────────────────\n"
    "Real-world performance cliff\n"
    "XGB-B WAPE: 67.72%\n"
    "(Peak: 76.54%, Bias: −191.9)",
    fc=C_RED_BG, ec=C_RED, title_color=C_RED, body_fs=7.1, align="left"
)

draw_box(
    axC, 68.5, 16.5, 30.5, 18.2,
    "Track 2b: Delay-Aware",
    "Train: Right-truncated\n"
    "Test:  Right-truncated\n"
    "───────────────────\n"
    "Joint nowcast + forecast\n"
    "XGB-B WAPE: 24.14% (p<0.001)\n"
    "(Peak weather gain: −1.39%, p=0.05)",
    fc=C_GREEN_BG, ec=C_GREEN, title_color=C_GREEN, body_fs=7.0, align="left"
)

# 底部：综合评估、解释与敏感性检验
draw_box(
    axC, 1.0, 1.0, 98.0, 11.8,
    "Statistical Evaluation, Formal Interpretability & Sensitivity Checks",
    "• Primary Metrics: WAPE (%), MAE, RMSE, Poisson Deviance — Stratified by Baseline / Ramp-up / Peak\n"
    "• Significance & Uncertainty: Newey-West HAC Diebold–Mariano tests (lag=6/13)  +  Poisson-scaled 95% Conformal Prediction Intervals\n"
    "• Explainability & Robustness: Exact TreeSHAP (Week 1 phases vs Week 2 shift)  |  Lab-only (CRITERIO=1) & Q85 threshold sensitivity",
    fc=C_GRAY_BG, ec=C_DARK, lw=1.1, body_fs=7.0, align="left"
)

# Panel C 箭头
draw_arrow(axC, 16.2, 37.8, 16.2, 35.1, color=C_BLUE, ls="--")
draw_arrow(axC, 50.0, 37.8, 50.0, 35.1, color=C_RED)
draw_arrow(axC, 83.8, 37.8, 83.8, 35.1, color=C_GREEN)

draw_arrow(axC, 16.2, 16.1, 16.2, 13.2, color=C_BLUE)
draw_arrow(axC, 50.0, 16.1, 50.0, 13.2, color=C_RED)
draw_arrow(axC, 83.8, 16.1, 83.8, 13.2, color=C_GREEN)

# 导出 300 DPI PNG 与 矢量 PDF
png_out = fig_dir / "Figure1_study_framework.png"
pdf_out = fig_dir / "Figure1_study_framework.pdf"
fig.savefig(png_out, dpi=300)
fig.savefig(pdf_out)
plt.close(fig)
print(f"完成！Figure 1 已保存至:\n  {png_out}\n  {pdf_out}")
