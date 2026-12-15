import shutil
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
fig_dir  = Path("outputs/figures")
pkg_png  = Path("Submission_Package_Dengue_Brazil_V4.0/02_Figures_PNG_300DPI")
pkg_pdf  = Path("Submission_Package_Dengue_Brazil_V4.0/03_Figures_Vector_PDF")
fig_dir.mkdir(parents=True, exist_ok=True)

def run_u7_nb_conformal(df, pred_col, embargo_d=35, win_len=90, eps=10.0):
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
                ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
                phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
                s_buf.append(abs(y_all[j] - mu_all[j]) / np.sqrt(mu_all[j] + phi * (mu_all[j] ** 2) + eps))
            ym, mm = np.asarray(ym_buf[-win_len:]), np.asarray(mm_buf[-win_len:])
            phi = float(np.clip((np.mean((ym - mm) ** 2 - mm)) / (np.mean(mm ** 2) + 1e-6), 0.0, 2.0)) if len(ym) >= 14 else 0.05
            rad = float(np.quantile(s_buf[-win_len:], 0.95)) * np.sqrt(mu_all[i] + phi * (mu_all[i] ** 2) + eps)
            lo_arr[i] = max(mu_all[i] - rad, 0.0)
            hi_arr[i] = mu_all[i] + rad
    return lo_arr, hi_arr

# 1. 加载数据并计算冻结的 2010–2020 城市 Q90 阈值
feat_df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
feat_df["muni6"] = feat_df["muni6"].astype(str)
feat_df = feat_df.sort_values(["muni6", "date"]).reset_index(drop=True)

if "cases_ma7" in feat_df.columns:
    ma7_col = "cases_ma7"
else:
    c_col = "cases" if "cases" in feat_df.columns else next(c for c in feat_df.columns if "case" in c.lower() and "rt_" not in c.lower())
    feat_df["_ma7"] = feat_df.groupby("muni6")[c_col].transform(lambda s: s.rolling(7, min_periods=1).mean())
    ma7_col = "_ma7"

hist_mask = (feat_df["date"] >= "2010-01-01") & (feat_df["date"] <= "2020-12-31")
q90_map = (feat_df.loc[hist_mask].groupby("muni6")[ma7_col].quantile(0.90) * 7.0).to_dict()

m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
m_df["date"] = pd.to_datetime(m_df["date"])
m_df["muni6"] = m_df["muni6"].astype(str)
m_df["thresh_7d"] = m_df["muni6"].map(q90_map)
_, m_df["e3nb_hi"] = run_u7_nb_conformal(m_df, "pred_M2_DelayAware_XGB", embargo_d=35)

# 2. 识别 11 次独立暴发波次 (间隔 >= 14 天) 并计算逐波次提前量
waves = []
for muni6, g in m_df.groupby("muni6", sort=True):
    g = g.sort_values("date").reset_index(drop=True)
    city = g["city"].iloc[0]
    thr = g["thresh_7d"].iloc[0]
    is_ob = g["target_7d_sum"].values >= thr
    ob_idx = np.where(is_ob)[0]
    if len(ob_idx) == 0:
        continue

    # 合并间隔 < 14 天的暴发日
    splits = np.where(np.diff(ob_idx) >= 14)[0] + 1
    groups = np.split(ob_idx, splits)
    for grp in groups:
        s_idx, e_idx = int(grp[0]), int(grp[-1])
        onset_dt = g.loc[s_idx, "date"]
        dur = len(grp)

        def get_lead(col_name):
            w_start = max(0, s_idx - 14)
            sub_vals = g.loc[w_start:e_idx, col_name].values
            hits = np.where(sub_vals >= thr)[0]
            if len(hits) == 0:
                return np.nan
            first_idx = w_start + int(hits[0])
            return float((onset_dt - g.loc[first_idx, "date"]).days)

        waves.append({
            "city": city,
            "onset": onset_dt,
            "label": f"{city} ({onset_dt.strftime('%Y-%m')})",
            "duration": dur,
            "M1_lead": get_lead("pred_M1_Naive_Deployment"),
            "M2_lead": get_lead("pred_M2_DelayAware_XGB"),
            "E3NB_lead": get_lead("e3nb_hi"),
        })

w_df = pd.DataFrame(waves).sort_values("onset").reset_index(drop=True)
w_df["wave_id"] = [f"W{i+1}: {lbl}" for i, lbl in enumerate(w_df["label"])]
print(f"Identified {len(w_df)} independent outbreak waves:")
print(w_df[["wave_id", "duration", "M1_lead", "M2_lead", "E3NB_lead"]].to_string(index=False))

# 3. 绘制 300 DPI 双栏图
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 9.0,
    "axes.titlesize": 10.2,
    "axes.titleweight": "bold",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

C_TIER1 = "#0072B2"  # E3-NB Upper Bound
C_TIER2 = "#009E73"  # M2 Point
C_NAIVE = "#D55E00"  # M1 Naive
C_DARK  = "#1F2933"

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), gridspec_kw={"width_ratios": [1.55, 1.0]}, facecolor="white")

# --- Panel A: 逐波次预警提前量 ---
y_pos = np.arange(len(w_df))[::-1]
offsets = {"E3NB_lead": 0.22, "M2_lead": 0.0, "M1_lead": -0.22}
styles = [
    ("E3NB_lead", "Tier 1: E3-NB Upper Bound (0/11 Missed)", C_TIER1, "o"),
    ("M2_lead",   "Tier 2: M2 Point Forecast (1/11 Missed)", C_TIER2, "s"),
    ("M1_lead",   "M1: Naive Deployment (9/11 Missed)",      C_NAIVE, "^"),
]

ax1.axvline(0.0, color=C_DARK, ls="--", lw=1.2, zorder=1)
ax1.axvspan(0, 15.5, color="#EFF6FF", alpha=0.45, zorder=0)

for col, lbl, color, marker in styles:
    dy = offsets[col]
    det_x, det_y, miss_y = [], [], []
    for i, row in w_df.iterrows():
        val = row[col]
        yp = y_pos[i] + dy
        if np.isfinite(val):
            ax1.hlines(yp, 0, val, color=color, lw=1.8, alpha=0.85, zorder=2)
            det_x.append(val)
            det_y.append(yp)
        else:
            miss_y.append(yp)
    ax1.scatter(det_x, det_y, color=color, marker=marker, s=46, edgecolor="white", lw=0.6, label=lbl, zorder=4)
    if miss_y:
        ax1.scatter([-6.2] * len(miss_y), miss_y, color=color, marker="x", s=42, lw=1.6, zorder=4)

ax1.text(-6.2, len(w_df) - 0.15, "Missed\nWave", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#991B1B")
ax1.text(0.3, len(w_df) - 0.15, "Wave Onset (0 d) → Earlier Warning", ha="left", va="bottom", fontsize=7.8, fontweight="bold", color=C_DARK)

ax1.set_yticks(y_pos)
ax1.set_yticklabels(w_df["wave_id"], fontsize=8.2)
ax1.set_xlim(-7.8, 15.5)
ax1.set_ylim(-0.7, len(w_df) + 0.4)
ax1.set_xlabel("Warning Lead Time Relative to Wave Onset (Days; Positive = Earlier)")
ax1.set_title("Wave-by-Wave Outbreak Detection & Lead Time (11 Waves, 2022–2023)", loc="left")
ax1.text(-0.06, 1.06, "A", transform=ax1.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax1.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.6)
ax1.grid(axis="x", linestyle="--", alpha=0.35)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

# --- Panel B: 两级预警综合指标对比 ---
metrics = ["Sensitivity\n(%)", "Precision\n(%)", "False Alarm\nRate (%)", "Waves\nDetected (%)"]
vals_m1   = [0.29,  33.33, 0.08, 2 / 11 * 100]
vals_m2   = [90.09, 79.27, 3.22, 10 / 11 * 100]
vals_e3nb = [99.14, 64.13, 7.59, 11 / 11 * 100]

xm = np.arange(len(metrics))
bw = 0.25
b1 = ax2.bar(xm - bw, vals_m1,   width=bw, color=C_NAIVE, edgecolor=C_DARK, lw=0.6, label="M1 Naive")
b2 = ax2.bar(xm,      vals_m2,   width=bw, color=C_TIER2, edgecolor=C_DARK, lw=0.6, label="Tier 2: M2 Point")
b3 = ax2.bar(xm + bw, vals_e3nb, width=bw, color=C_TIER1, edgecolor=C_DARK, lw=0.6, label="Tier 1: E3-NB Upper")

for bars in (b1, b2, b3):
    for bar in bars:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=C_DARK)

ax2.set_xticks(xm)
ax2.set_xticklabels(metrics, fontsize=8.2)
ax2.set_ylim(0, 114)
ax2.set_ylabel("Percentage (%)")
ax2.set_title("Two-Tier Operational Alert Trade-Offs (Frozen Q90)", loc="left")
ax2.text(-0.06, 1.06, "B", transform=ax2.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax2.legend(loc="upper center", ncol=3, frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.3)
ax2.grid(axis="y", linestyle="--", alpha=0.35)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

fig.tight_layout()

out_png = fig_dir / "V4_1_Figure_EarlyWarning_Waves.png"
out_pdf = fig_dir / "V4_1_Figure_EarlyWarning_Waves.pdf"
fig.savefig(out_png, dpi=300)
fig.savefig(out_pdf)
plt.close(fig)

print(f"\nDone! Early-warning figure saved to:\n  {out_png.resolve()}\n  {out_pdf.resolve()}")

if pkg_png.exists() and pkg_pdf.exists():
    shutil.copy2(out_png, pkg_png / "Figure_7_Outbreak_Early_Warning_Waves.png")
    shutil.copy2(out_pdf, pkg_pdf / "Figure_7_Outbreak_Early_Warning_Waves.pdf")
    print("Synced to Submission Package (02_Figures_PNG_300DPI & 03_Figures_Vector_PDF)!")
