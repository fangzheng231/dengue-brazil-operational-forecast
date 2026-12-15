from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig_dir = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

fig, ax = plt.subplots(figsize=(13.6, 8.6), facecolor="white")
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis("off")

# ---------------------------------------------------------
# Palette (Clean academic, colorblind-safe)
# ---------------------------------------------------------
C_NAVY   = "#1B365D"
C_BLUE   = "#0072B2"
C_TEAL   = "#008080"
C_AMBER  = "#C87A00"
C_CORAL  = "#C0392B"
C_SLATE  = "#334155"
C_BORDER = "#CBD5E1"

BG_GRAY  = "#F8FAFC"
BG_BLUE  = "#EFF6FF"
BG_TEAL  = "#F0FDFA"
BG_AMBER = "#FFFBEB"
BG_CORAL = "#FEF2F2"
BG_VAL   = "#F1F5F9"

def draw_card(x, y, w, h, fc, ec, lw=1.2, radius=1.0, zorder=2):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.2,rounding_size={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder
    )
    ax.add_patch(patch)
    return patch

def draw_badge(x, y, w, h, text, fc, tc="white", fs=8.0):
    draw_card(x, y, w, h, fc=fc, ec=fc, lw=0.5, radius=0.6, zorder=4)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold", color=tc, zorder=5)

def draw_arrow(x1, y1, x2, y2, color=C_SLATE, lw=1.6):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=6,head_width=3.8",
        color=color, linewidth=lw, zorder=6
    )
    ax.add_patch(arr)

# ---------------------------------------------------------
# Title Banner
# ---------------------------------------------------------
ax.text(
    42.0, 97.6,
    "End-to-End Operational Dengue Forecasting Framework Under Real-World Surveillance Constraints (V4.0)",
    ha="center", va="center", fontsize=12.5, fontweight="bold", color=C_NAVY
)
ax.text(
    42.0, 94.7,
    "8 Brazilian Municipalities (6 Köppen Climates)  •  1,635,729 Confirmed Cases (2010–2023)  •  Strictly Causal Replay",
    ha="center", va="center", fontsize=9.0, color=C_SLATE
)

# ---------------------------------------------------------
# Layer 0: Multi-Source Data Input (y: 82.0 to 91.5)
# ---------------------------------------------------------
draw_card(1.5, 81.8, 81.0, 10.2, fc=BG_GRAY, ec=C_BORDER, lw=1.1, radius=1.0)
draw_badge(2.6, 89.2, 16.5, 2.6, "INPUTS: MULTI-SOURCE", fc=C_NAVY, fs=7.5)

inputs = [
    (2.8,  "SINAN Surveillance", "1,635,729 confirmed cases\nOnset & notification dates\n2014 coding harmonized"),
    (29.8, "ERA5-Land & ERA5",   "Daily 2m Tmean, Tmax, Tmin\nMagnus–Tetens RH (0.1°)\nTotal precipitation (0.25°)"),
    (56.8, "IBGE & Geography",   "Annual municipal population\nLat/Lon & 6 Köppen zones\nTransferable static priors"),
]
for ix, title, desc in inputs:
    draw_card(ix, 82.6, 24.4, 6.2, fc="white", ec="#94A3B8", lw=0.9, radius=0.7, zorder=3)
    ax.text(ix + 12.2, 87.4, title, ha="center", va="center", fontsize=8.6, fontweight="bold", color=C_NAVY, zorder=4)
    ax.text(ix + 12.2, 84.5, desc, ha="center", va="center", fontsize=7.4, color=C_SLATE, linespacing=1.22, zorder=4)

draw_arrow(42.0, 81.6, 42.0, 78.6)

# ---------------------------------------------------------
# Layer 1: Pseudo-Prospective As-of Reconstruction (RQ1) (y: 66.2 to 78.2)
# ---------------------------------------------------------
draw_card(1.5, 66.2, 81.0, 12.0, fc=BG_BLUE, ec=C_BLUE, lw=1.2, radius=1.0)
draw_badge(2.6, 75.4, 29.5, 2.6, "LAYER 1 (RQ1): PSEUDO-PROSPECTIVE AS-OF REPLAY", fc=C_BLUE, fs=7.4)

l1_boxes = [
    (2.8,  24.4, "Right-Truncated Replay", "Strict filter: DT_NOTIFIC ≤ t\nReporting lag a ∈ [0, 28 d]\nMedian delay 3.0 d (IQR 1–6 d)"),
    (29.8, 24.4, "Rolling Completeness F(a)", "Monthly causal window [t−365, t−29]\nEmpirical-Bayes shrinkage (w₀=200)\nCompleteness: 12% (0d) → 85% (7d)"),
    (56.8, 24.4, "Bayesian Nowcasting", "Binomial–Gamma–Poisson posterior\nTrailing 7d WAPE: 53.0% → 17.1%\nOutputs mean, 95% CrI & uncertainty"),
]
for bx, bw, title, desc in l1_boxes:
    draw_card(bx, 67.2, bw, 7.6, fc="white", ec=C_BLUE, lw=0.8, radius=0.7, zorder=3)
    ax.text(bx + bw / 2, 73.3, title, ha="center", va="center", fontsize=8.4, fontweight="bold", color=C_BLUE, zorder=4)
    ax.text(bx + bw / 2, 69.8, desc, ha="center", va="center", fontsize=7.3, color=C_SLATE, linespacing=1.24, zorder=4)

draw_arrow(42.0, 66.0, 42.0, 63.0)

# ---------------------------------------------------------
# Layer 2: Multi-Source Feature Representation (y: 51.6 to 62.6)
# ---------------------------------------------------------
draw_card(1.5, 51.6, 81.0, 11.0, fc=BG_GRAY, ec=C_BORDER, lw=1.1, radius=1.0)
draw_badge(2.6, 59.8, 25.5, 2.6, "LAYER 2: FEATURE REPRESENTATION", fc=C_SLATE, fs=7.4)

l2_boxes = [
    (2.8,  18.5, "Delay-Aware Lags", "As-of cases, growth\nNowcast & completeness\nCalendar seasonality"),
    (22.6, 19.5, "Meteorology Ablation", "W0 (none) vs W1 (14-feat)\nvs W4 (1–28d DLNM)\nEvaluated at Wk 1 & Wk 2"),
    (43.4, 18.5, "Transferable Priors", "Lat/Lon, log(Pop)\nClimate indicators\n(Replaces city one-hot)"),
    (63.2, 18.0, "Population Offset", "Centered base_margin:\nlog(Pop_i × r_train)\nScale-invariant counts"),
]
for bx, bw, title, desc in l2_boxes:
    draw_card(bx, 52.5, bw, 6.8, fc="white", ec="#94A3B8", lw=0.8, radius=0.7, zorder=3)
    ax.text(bx + bw / 2, 57.9, title, ha="center", va="center", fontsize=8.1, fontweight="bold", color=C_NAVY, zorder=4)
    ax.text(bx + bw / 2, 54.8, desc, ha="center", va="center", fontsize=7.1, color=C_SLATE, linespacing=1.22, zorder=4)

draw_arrow(42.0, 51.4, 42.0, 48.4)

# ---------------------------------------------------------
# Layer 3: Global Panel Forecasting & Spatial Transfer (RQ2) (y: 35.8 to 48.0)
# ---------------------------------------------------------
draw_card(1.5, 35.8, 81.0, 12.2, fc=BG_TEAL, ec=C_TEAL, lw=1.2, radius=1.0)
draw_badge(2.6, 45.2, 33.5, 2.6, "LAYER 3 (RQ2): GLOBAL FORECASTING & SPATIAL TRANSFER", fc=C_TEAL, fs=7.4)

l3_boxes = [
    (2.8,  25.2, "Delay-Aware Tracks (M0–M4)", "Global Poisson XGBoost (count:poisson)\nM1 Naive: 67.7% → M3 Nowcast: 32.0%\nM2 Delay-Aware: 24.1% (M4: 24.2%)"),
    (29.3, 25.2, "8-Fold LOCO-CV (Zero-Shot)", "Unseen city at training; local lags at test\nMicro-WAPE: 15.64% vs 14.24% In-Domain\n5/8 cities non-significant transfer gap"),
    (55.8, 25.4, "1-Year Few-Shot Adaptation", "Joint retraining with 1-yr (2021) data\nHalves gap in distinct São Paulo (Cfa):\n17.41% → 15.35% (−2.06 pp)"),
]
for bx, bw, title, desc in l3_boxes:
    draw_card(bx, 36.8, bw, 7.8, fc="white", ec=C_TEAL, lw=0.8, radius=0.7, zorder=3)
    ax.text(bx + bw / 2, 43.1, title, ha="center", va="center", fontsize=8.3, fontweight="bold", color=C_TEAL, zorder=4)
    ax.text(bx + bw / 2, 39.5, desc, ha="center", va="center", fontsize=7.2, color=C_SLATE, linespacing=1.24, zorder=4)

draw_arrow(42.0, 35.6, 42.0, 32.6)

# ---------------------------------------------------------
# Layer 4: Maturity-Aware Uncertainty Calibration (RQ3) (y: 19.6 to 32.2)
# ---------------------------------------------------------
draw_card(1.5, 19.6, 81.0, 12.6, fc=BG_AMBER, ec=C_AMBER, lw=1.2, radius=1.0)
draw_badge(2.6, 29.4, 38.0, 2.6, "LAYER 4 (RQ3): 35-DAY MATURITY-AWARE CONFORMAL CALIBRATION", fc=C_AMBER, fs=7.4)

l4_boxes = [
    (2.8,  25.2, "35-Day Label Maturity Embargo", "7-d forecast horizon + 28-d reporting\nStrictly causal 90-d residual buffer\nSensitivity: 7d, 42d, 60d & 30–120d win"),
    (29.3, 25.2, "U7: NB-MoM Overdispersed Scaling", "s_t = |y_t − μ̂_t| / √(μ̂_t + φ̂_t μ̂_t² + ε)\nCausal rolling φ̂_t captures surge variance\nAvoids CQR interval explosion (>900)"),
    (55.8, 25.4, "End-to-End E3-NB Calibration", "M0+U7: 95.5% Peak (Winkler 320.5)\nE3-NB (M2+U7): 92.2% Peak (+18.1 pp)\nWinkler −318.9 vs Poisson U3 (p<0.01)"),
]
for bx, bw, title, desc in l4_boxes:
    draw_card(bx, 20.6, bw, 8.2, fc="white", ec=C_AMBER, lw=0.8, radius=0.7, zorder=3)
    ax.text(bx + bw / 2, 27.3, title, ha="center", va="center", fontsize=8.2, fontweight="bold", color=C_AMBER, zorder=4)
    ax.text(bx + bw / 2, 23.4, desc, ha="center", va="center", fontsize=7.2, color=C_SLATE, linespacing=1.24, zorder=4)

draw_arrow(42.0, 19.4, 42.0, 16.4)

# ---------------------------------------------------------
# Layer 5: Operational Outputs & Two-Tier Early Warning (y: 3.0 to 16.0)
# ---------------------------------------------------------
draw_card(1.5, 3.0, 81.0, 13.0, fc=BG_CORAL, ec=C_CORAL, lw=1.3, radius=1.0)
draw_badge(2.6, 13.2, 37.5, 2.6, "OUTPUTS: OPERATIONAL TWO-TIER OUTBREAK EARLY WARNING", fc=C_CORAL, fs=7.4)

l5_boxes = [
    (2.8,  38.2, "Tier 1 — Preparedness Alert (E3-NB Upper Bound ≥ Q90)",
     "Sensitivity: 99.14%  |  Missed Waves: 0 / 11 (Zero Misses)\nMedian Lead Time: 12.0 days  |  AUPRC: 0.918  |  FAR: 7.59%\nAction: Pre-position vector control & clinical surge staffing"),
    (42.6, 38.6, "Tier 2 — Surge Activation (M2 Point Forecast ≥ Q90)",
     "Sensitivity: 90.09%  |  Precision: 79.27%  |  FAR: 3.22%\nMedian Lead Time: 5.0 days  |  AUPRC: 0.911  |  vs M1 Naive (0.29%)\nAction: Activate inpatient surge beds & emergency triage"),
]
for bx, bw, title, desc in l5_boxes:
    draw_card(bx, 4.0, bw, 8.6, fc="white", ec=C_CORAL, lw=0.9, radius=0.7, zorder=3)
    ax.text(bx + bw / 2, 11.1, title, ha="center", va="center", fontsize=8.3, fontweight="bold", color=C_CORAL, zorder=4)
    ax.text(bx + bw / 2, 7.1, desc, ha="center", va="center", fontsize=7.4, color=C_SLATE, linespacing=1.30, zorder=4)

# ---------------------------------------------------------
# Right Side Cross-Cutting Validation Column (x: 84.5 to 98.8)
# ---------------------------------------------------------
draw_card(84.5, 3.0, 14.2, 89.0, fc=BG_VAL, ec=C_NAVY, lw=1.3, radius=1.0)
draw_badge(85.3, 88.2, 12.6, 3.2, "VALIDATION &\nINFERENCE", fc=C_NAVY, fs=7.3)

val_blocks = [
    (73.5, 13.2, "Temporal Split", "Dev / 5-Fold CV:\n2010–2021\n\nLocked Holdout:\n2022–2023\n(5,784 city-days)"),
    (58.5, 13.5, "Epidemic Phases", "Frozen 2010–2020\ncity thresholds:\n• Baseline\n• Ramp-up (Q75)\n• Peak (Q90)"),
    (42.5, 14.5, "Statistical Tests", "City-stratified\n14-d Paired Block\nBootstrap (B=1000)\n\nHolm–Bonferroni\n& HAC DM Tests"),
    (25.5, 15.5, "Sensitivity Audits", "• Lab-only (CRIT=1)\n• Alt Peak (Q85)\n• 7/35/42/60d Emb.\n• 30–120d Windows\n• Week 2 (t+8..14)"),
    (5.0,  19.0, "Open Science &\nTRIPOD+AI", "De-identified\npublic SINAN,\nERA5 & IBGE\n\nDeterministic\nPython pipeline\n& Checklist"),
]
for vy, vh, vtitle, vdesc in val_blocks:
    draw_card(85.4, vy, 12.4, vh, fc="white", ec="#94A3B8", lw=0.8, radius=0.6, zorder=3)
    ax.text(91.6, vy + vh - 2.0, vtitle, ha="center", va="center", fontsize=7.8, fontweight="bold", color=C_NAVY, zorder=4)
    ax.text(91.6, vy + (vh - 3.2) / 2, vdesc, ha="center", va="center", fontsize=6.9, color=C_SLATE, linespacing=1.22, zorder=4)

# Dashed connector lines from Validation column to main layers
for cy in [72.2, 57.1, 41.9, 25.9, 9.5]:
    ax.plot([82.5, 84.5], [cy, cy], color=C_NAVY, ls="--", lw=1.0, zorder=5)

out_png = fig_dir / "V4_Figure1_Framework.png"
out_pdf = fig_dir / "V4_Figure1_Framework.pdf"
fig.savefig(out_png, dpi=300)
fig.savefig(out_pdf)
plt.close(fig)
print(f"Done! V4.0 Figure 1 saved to:\n  {out_png.resolve()}\n  {out_pdf.resolve()}")
