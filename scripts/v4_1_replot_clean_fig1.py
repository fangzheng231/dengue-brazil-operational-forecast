import shutil
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig_dir = Path("outputs/figures")
pkg_png = Path("Submission_Package_Dengue_Brazil_V4.0/02_Figures_PNG_300DPI")
pkg_pdf = Path("Submission_Package_Dengue_Brazil_V4.0/03_Figures_Vector_PDF")
fig_dir.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

fig, ax = plt.subplots(figsize=(12.6, 7.2), facecolor="white")
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis("off")

# ---------------------------------------------------------
# Clean Academic Palette
# ---------------------------------------------------------
C_NAVY   = "#1E3A5F"
C_BLUE   = "#0072B2"
C_TEAL   = "#008080"
C_AMBER  = "#B45309"
C_CORAL  = "#B91C1C"
C_SLATE  = "#334155"
C_MUTED  = "#64748B"

BG_GRAY  = "#F8FAFC"
BG_BLUE  = "#EFF6FF"
BG_TEAL  = "#F0FDFA"
BG_AMBER = "#FFFBEB"
BG_VAL   = "#F1F5F9"

def card(x, y, w, h, fc, ec, lw=1.2, r=1.0, z=2):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.2,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=z
    ))

def tag(x, y, w, h, text, fc, fs=8.3):
    card(x, y, w, h, fc=fc, ec=fc, lw=0.4, r=0.6, z=4)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold", color="white", zorder=5)

def arrow(x1, y1, x2, y2, color=C_SLATE):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=6.5,head_width=4.0",
        color=color, linewidth=1.6, zorder=6
    ))

# ---------------------------------------------------------
# Title
# ---------------------------------------------------------
ax.text(
    50.0, 96.8,
    "Operational Dengue Forecasting Framework Under Real-World Surveillance Constraints (V4.1)",
    ha="center", va="center", fontsize=12.8, fontweight="bold", color=C_NAVY
)
ax.text(
    50.0, 93.4,
    "8 Brazilian Municipalities (6 Köppen Climates)  •  1.64M Confirmed Cases (2010–2023)  •  Availability-Aware Replay",
    ha="center", va="center", fontsize=9.2, color=C_MUTED
)

# ---------------------------------------------------------
# Row 1: Multi-Source Inputs (y: 78.5 to 89.5)
# ---------------------------------------------------------
card(2.0, 78.5, 96.0, 11.0, fc=BG_GRAY, ec="#CBD5E1", lw=1.1)
tag(3.4, 86.7, 21.0, 3.0, "1. MULTI-SOURCE INPUTS", fc=C_NAVY)

r1 = [
    (3.5,  "SINAN Surveillance",  "Onset & notification dates\n2014 coding harmonized"),
    (35.5, "ERA5-Land & ERA5",    "Daily Temp, RH (0.1°)\n& Precipitation (0.25°)"),
    (67.5, "IBGE & Geography",    "Annual population offset\n& 6 Köppen climate priors"),
]
for bx, title, desc in r1:
    card(bx, 79.6, 29.0, 6.2, fc="white", ec="#94A3B8", lw=0.9, r=0.7, z=3)
    ax.text(bx + 14.5, 84.3, title, ha="center", va="center", fontsize=9.4, fontweight="bold", color=C_NAVY, zorder=4)
    ax.text(bx + 14.5, 81.4, desc,  ha="center", va="center", fontsize=8.3, color=C_SLATE, linespacing=1.25, zorder=4)

arrow(50.0, 78.2, 50.0, 74.6)

# ---------------------------------------------------------
# Row 2: RQ1 — Reporting-Delay Replay & Features (y: 59.5 to 74.2)
# ---------------------------------------------------------
card(2.0, 59.5, 96.0, 14.7, fc=BG_BLUE, ec=C_BLUE, lw=1.2)
tag(3.4, 71.4, 38.0, 3.0, "2. RQ1: REPORTING-DELAY REPLAY & FEATURES", fc=C_BLUE)

r2 = [
    (3.5,  "Pseudo-Prospective Replay",  "Right-truncation: DT_NOTIFIC ≤ t\nReporting lag window: 0–28 days"),
    (35.5, "Empirical-Bayes Nowcasting", "Monthly completeness F(a) shrinkage\nGamma–Poisson posterior counts"),
    (67.5, "Transferable Features",      "Delay-aware lags & seasonality\nStatic priors + log-pop offset"),
]
for bx, title, desc in r2:
    card(bx, 60.8, 29.0, 9.2, fc="white", ec=C_BLUE, lw=0.85, r=0.7, z=3)
    ax.text(bx + 14.5, 67.6, title, ha="center", va="center", fontsize=9.3, fontweight="bold", color=C_BLUE, zorder=4)
    ax.text(bx + 14.5, 63.6, desc,  ha="center", va="center", fontsize=8.3, color=C_SLATE, linespacing=1.32, zorder=4)

arrow(50.0, 59.2, 50.0, 55.6)

# ---------------------------------------------------------
# Row 3: RQ2 — Global Forecasting & Spatial Transfer (y: 40.5 to 55.2)
# ---------------------------------------------------------
card(2.0, 40.5, 96.0, 14.7, fc=BG_TEAL, ec=C_TEAL, lw=1.2)
tag(3.4, 52.4, 41.0, 3.0, "3. RQ2: GLOBAL FORECASTING & SPATIAL TRANSFER", fc=C_TEAL)

r3 = [
    (3.5,  44.8, "Global Panel Poisson XGBoost (In-Domain)",
     "Population-offset count model (7-d & 14-d horizons)\nTracks M0–M4 vs. Raw & Nowcast-Adjusted Persistence"),
    (51.7, 44.8, "8-Fold LOCO-CV (Held-Out Municipalities)",
     "Finalized & Real-Time Zero-Shot transfer (E5)\n1-Year local few-shot adaptation (E6)"),
]
for bx, bw, title, desc in r3:
    card(bx, 41.8, bw, 9.2, fc="white", ec=C_TEAL, lw=0.85, r=0.7, z=3)
    ax.text(bx + bw / 2, 48.6, title, ha="center", va="center", fontsize=9.4, fontweight="bold", color=C_TEAL, zorder=4)
    ax.text(bx + bw / 2, 44.6, desc,  ha="center", va="center", fontsize=8.4, color=C_SLATE, linespacing=1.35, zorder=4)

arrow(50.0, 40.2, 50.0, 36.6)

# ---------------------------------------------------------
# Row 4: RQ3 — Uncertainty Calibration & Two-Tier Alerts (y: 20.5 to 36.2)
# ---------------------------------------------------------
card(2.0, 20.5, 96.0, 15.7, fc=BG_AMBER, ec=C_AMBER, lw=1.2)
tag(3.4, 33.4, 46.0, 3.0, "4. RQ3: UNCERTAINTY CALIBRATION & EARLY WARNING", fc=C_AMBER)

r4 = [
    (3.5,  44.8, "35-Day Embargo NB-Inspired Conformal (U7)",
     "7-d horizon + 28-d reporting window; 90-d rolling buffer\nIn-domain (E3-NB) & Held-out (E5-NB-Global / Local, E6-NB)",
     C_AMBER),
    (51.7, 44.8, "Two-Tier Municipal Outbreak Early Warning",
     "Evaluated against frozen 2010–2020 city Q90 thresholds\nTier 1: E3-NB Upper Bound (Prep)  |  Tier 2: M2 Point (Surge)",
     C_CORAL),
]
for bx, bw, title, desc, col in r4:
    card(bx, 21.8, bw, 10.2, fc="white", ec=col, lw=0.95, r=0.7, z=3)
    ax.text(bx + bw / 2, 29.4, title, ha="center", va="center", fontsize=9.4, fontweight="bold", color=col, zorder=4)
    ax.text(bx + bw / 2, 25.0, desc,  ha="center", va="center", fontsize=8.3, color=C_SLATE, linespacing=1.38, zorder=4)

# ---------------------------------------------------------
# Bottom Strip: Cross-Cutting Validation & Governance (y: 4.0 to 16.2)
# ---------------------------------------------------------
card(2.0, 4.0, 96.0, 12.2, fc=BG_VAL, ec=C_NAVY, lw=1.1)
tag(3.4, 13.4, 31.0, 2.8, "CROSS-CUTTING VALIDATION", fc=C_NAVY, fs=8.0)

val_items = [
    (3.5,  "Temporal Split",      "Dev: 2010–2021 (5-fold CV)\nHoldout: 2022–2023"),
    (27.5, "Statistical Tests",   "14-d Paired Block Bootstrap\n& Holm–Bonferroni"),
    (51.5, "Ablations & Audits",  "Wk 1–2 Weather (W0/W1/W4)\nLab-only & Embargo Checks"),
    (75.5, "Reporting Standard",  "Public SINAN / ERA5 / IBGE\nTRIPOD+AI Compliant"),
]
for vx, vt, vd in val_items:
    card(vx, 5.0, 21.0, 7.2, fc="white", ec="#94A3B8", lw=0.8, r=0.6, z=3)
    ax.text(vx + 10.5, 10.4, vt, ha="center", va="center", fontsize=8.7, fontweight="bold", color=C_NAVY, zorder=4)
    ax.text(vx + 10.5, 7.1,  vd, ha="center", va="center", fontsize=7.9, color=C_SLATE, linespacing=1.25, zorder=4)

out_png = fig_dir / "V4_Figure1_Framework.png"
out_pdf = fig_dir / "V4_Figure1_Framework.pdf"
fig.savefig(out_png, dpi=300)
fig.savefig(out_pdf)
plt.close(fig)

print(f"Done! Clean V4.1 Figure 1 saved to:\n  {out_png.resolve()}\n  {out_pdf.resolve()}")

if pkg_png.exists() and pkg_pdf.exists():
    shutil.copy2(out_png, pkg_png / "Figure_1_Framework.png")
    shutil.copy2(out_pdf, pkg_pdf / "Figure_1_Framework.pdf")
    print("Synced Figure 1 to Submission Package!")
