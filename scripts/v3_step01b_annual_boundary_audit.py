from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


# ==========================================================
# V3 STEP 01B
# Annual-boundary reporting truncation audit
# ==========================================================

REPORT = Path("outputs/reports/v3")
FIGURE = Path("outputs/figures/v3")

REPORT.mkdir(parents=True, exist_ok=True)
FIGURE.mkdir(parents=True, exist_ok=True)

PATH = Path(
    "data/interim/clean_confirmed_events_2010_2023.parquet"
)

df = pd.read_parquet(PATH)

df["onset_date"] = pd.to_datetime(df["onset_date"])
df["notif_date"] = pd.to_datetime(df["notif_date"])

df["onset_year"] = df["onset_date"].dt.year
df["notif_year"] = df["notif_date"].dt.year
df["onset_month"] = df["onset_date"].dt.month

df["delay"] = (
    df["notif_date"] - df["onset_date"]
).dt.days

df["cross_year"] = (
    df["notif_year"] > df["onset_year"]
)

df["year_end"] = pd.to_datetime(
    df["onset_year"].astype(str) + "-12-31"
)

df["days_to_year_end"] = (
    df["year_end"] - df["onset_date"]
).dt.days

df["exceeds_year_end"] = (
    df["delay"] > df["days_to_year_end"]
)

df["gt28"] = df["delay"] > 28
df["gt60"] = df["delay"] > 60
df["gt90"] = df["delay"] > 90

print("=" * 85)
print("V3 STEP 01B: ANNUAL BOUNDARY TRUNCATION AUDIT")
print("=" * 85)

# ----------------------------------------------------------
# 1. Overall cross-year reporting
# ----------------------------------------------------------

n = len(df)
n_cross = int(df["cross_year"].sum())

print("\n[1] OVERALL CROSS-YEAR REPORTING")
print("Total records:", f"{n:,}")
print("Cross-year notifications:", f"{n_cross:,}")
print("Cross-year percentage:", f"{100*n_cross/n:.6f}%")

print(
    "Delay exceeds days to year-end:",
    int(df["exceeds_year_end"].sum())
)

print(
    "Onset year equals notification year:",
    int((df["onset_year"] == df["notif_year"]).sum())
)

print("\nOnset-year / notification-year combinations:")

year_matrix = pd.crosstab(
    df["onset_year"],
    df["notif_year"]
)

print(year_matrix.to_string())

year_matrix.to_csv(
    REPORT / "v3_cross_year_matrix.csv",
    encoding="utf-8-sig"
)

# ----------------------------------------------------------
# 2. Annual cross-year statistics
# ----------------------------------------------------------

annual = (
    df.groupby("onset_year")
    .agg(
        n=("delay", "size"),
        cross_year_n=("cross_year", "sum"),
        max_delay=("delay", "max"),
        gt28_pct=("gt28", "mean"),
        gt60_pct=("gt60", "mean"),
    )
    .reset_index()
)

annual["cross_year_pct"] = (
    100 * annual["cross_year_n"] / annual["n"]
)

annual["gt28_pct"] *= 100
annual["gt60_pct"] *= 100

print("\n[2] CROSS-YEAR REPORTING BY YEAR")

print(
    annual.to_string(
        index=False,
        float_format=lambda x: f"{x:.5f}"
    )
)

annual.to_csv(
    REPORT / "v3_cross_year_by_year.csv",
    index=False,
    encoding="utf-8-sig"
)

# ----------------------------------------------------------
# 3. Monthly delay statistics
# ----------------------------------------------------------

def q95(x):
    return float(np.quantile(
        x, 0.95, method="inverted_cdf"
    ))

def q99(x):
    return float(np.quantile(
        x, 0.99, method="inverted_cdf"
    ))

def q999(x):
    return float(np.quantile(
        x, 0.999, method="inverted_cdf"
    ))

monthly = (
    df.groupby("onset_month")
    .agg(
        n=("delay", "size"),
        median_delay=("delay", "median"),
        p95=("delay", q95),
        p99=("delay", q99),
        p999=("delay", q999),
        max_delay=("delay", "max"),
        cross_year_n=("cross_year", "sum"),
        gt28_pct=("gt28", "mean"),
        gt60_pct=("gt60", "mean"),
        gt90_pct=("gt90", "mean"),
    )
    .reset_index()
)

for c in ["gt28_pct", "gt60_pct", "gt90_pct"]:
    monthly[c] *= 100

print("\n[3] MONTHLY REPORTING DELAY")

print(
    monthly.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

monthly.to_csv(
    REPORT / "v3_delay_by_month.csv",
    index=False,
    encoding="utf-8-sig"
)

# ----------------------------------------------------------
# 4. Year-end remaining time
# ----------------------------------------------------------

df["remaining_group"] = pd.cut(
    df["days_to_year_end"],
    bins=[-1, 7, 14, 28, 60, 90, 180, 366],
    labels=[
        "0-7d",
        "8-14d",
        "15-28d",
        "29-60d",
        "61-90d",
        "91-180d",
        "181-366d",
    ]
)

boundary = (
    df.groupby("remaining_group", observed=True)
    .agg(
        n=("delay", "size"),
        p95=("delay", q95),
        p99=("delay", q99),
        max_delay=("delay", "max"),
        cross_year_n=("cross_year", "sum"),
        gt28_pct=("gt28", "mean"),
        gt60_pct=("gt60", "mean"),
    )
    .reset_index()
)

boundary["gt28_pct"] *= 100
boundary["gt60_pct"] *= 100

print("\n[4] REMAINING DAYS TO YEAR-END")

print(
    boundary.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

boundary.to_csv(
    REPORT / "v3_year_end_boundary_stats.csv",
    index=False,
    encoding="utf-8-sig"
)

# ----------------------------------------------------------
# 5. Development-period sensitivity
# ----------------------------------------------------------

dev = df.loc[df["onset_year"] <= 2021]

cohorts = {
    "All_development": dev,
    "Exclude_Q4": dev.loc[
        dev["onset_month"] <= 9
    ],
    "Exclude_Q3_Q4": dev.loc[
        dev["onset_month"] <= 6
    ],
    "At_least_90d_before_year_end": dev.loc[
        dev["days_to_year_end"] >= 90
    ],
    "At_least_180d_before_year_end": dev.loc[
        dev["days_to_year_end"] >= 180
    ],
}

rows = []

for name, g in cohorts.items():

    x = g["delay"].to_numpy()

    row = {
        "cohort": name,
        "n": len(x),
        "p50": np.quantile(
            x, .50, method="inverted_cdf"
        ),
        "p95": np.quantile(
            x, .95, method="inverted_cdf"
        ),
        "p99": np.quantile(
            x, .99, method="inverted_cdf"
        ),
        "p999": np.quantile(
            x, .999, method="inverted_cdf"
        ),
    }

    for d in [28, 60, 90, 180]:
        row[f"tail_gt_{d}d_pct"] = (
            100 * np.mean(x > d)
        )

    rows.append(row)

sensitivity = pd.DataFrame(rows)

print("\n[5] DEVELOPMENT PERIOD SENSITIVITY")

print(
    sensitivity.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

sensitivity.to_csv(
    REPORT / "v3_annual_truncation_sensitivity.csv",
    index=False,
    encoding="utf-8-sig"
)

# ----------------------------------------------------------
# 6. Visual diagnosis
# ----------------------------------------------------------

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,
})

fig, axes = plt.subplots(
    2, 2,
    figsize=(11, 8),
    constrained_layout=True
)

# A. Delay against remaining days in calendar year

ax = axes[0, 0]

hist = ax.hist2d(
    df["days_to_year_end"],
    df["delay"],
    bins=[73, 72],
    range=[[0, 366], [0, 360]],
    norm=matplotlib.colors.LogNorm(),
    cmap="viridis"
)

ax.plot(
    [0, 360],
    [0, 360],
    color="red",
    ls="--",
    lw=1.5,
    label="Calendar-year boundary"
)

ax.set_xlabel("Days remaining to December 31")
ax.set_ylabel("Reporting delay (days)")
ax.set_title("Annual-boundary diagnostic", loc="left")
ax.text(-0.06, 1.06, "A", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False, fontsize=8)

fig.colorbar(
    hist[3],
    ax=ax,
    label="Case count"
)

# B. Monthly delay tail

ax = axes[0, 1]

for c, label in [
    ("gt28_pct", ">28 days"),
    ("gt60_pct", ">60 days"),
    ("gt90_pct", ">90 days"),
]:
    ax.plot(
        monthly["onset_month"],
        monthly[c],
        marker="o",
        label=label
    )

ax.set_xticks(range(1, 13))
ax.set_xlabel("Onset month")
ax.set_ylabel("Late notifications (%)")
ax.set_title("Monthly delay tail", loc="left")
ax.text(-0.06, 1.06, "B", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False)

# C. Monthly quantiles

ax = axes[1, 0]

for c, label in [
    ("median_delay", "Median"),
    ("p95", "P95"),
    ("p99", "P99"),
    ("p999", "P99.9"),
]:
    ax.plot(
        monthly["onset_month"],
        monthly[c],
        marker="o",
        label=label
    )

ax.set_xticks(range(1, 13))
ax.set_xlabel("Onset month")
ax.set_ylabel("Reporting delay (days)")
ax.set_title("Monthly delay quantiles", loc="left")
ax.text(-0.06, 1.06, "C", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False)

# D. Cross-year reporting by onset year

ax = axes[1, 1]

ax.bar(
    annual["onset_year"],
    annual["cross_year_pct"]
)

ax.set_xlabel("Onset year")
ax.set_ylabel("Cross-year notifications (%)")
ax.set_title("Cross-year reporting", loc="left")
ax.text(-0.06, 1.06, "D", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")

fig.savefig(
    FIGURE / "Fig_S2_Annual_Boundary_Audit.png",
    dpi=600,
    bbox_inches="tight"
)

fig.savefig(
    FIGURE / "Fig_S2_Annual_Boundary_Audit.pdf",
    bbox_inches="tight"
)

plt.close(fig)

# ----------------------------------------------------------
# 7. Diagnostic conclusion
# ----------------------------------------------------------

print("\n[6] DIAGNOSTIC FLAG")

historical = df.loc[df["onset_year"] <= 2022]

historical_cross = int(
    historical["cross_year"].sum()
)

print(
    "Cross-year notifications before 2023:",
    historical_cross
)

if historical_cross == 0:

    print("FLAG: HIGH PRIORITY")
    print(
        "No historical cross-year notifications found."
    )
    print(
        "Inspect raw-data extraction and cleaning rules."
    )
    print(
        "Annual-boundary truncation is strongly suspected."
    )

else:

    print(
        "Cross-year notifications are present."
    )
    print(
        "Partial truncation remains possible."
    )

print("\n" + "=" * 85)
print("V3 STEP 01B COMPLETED")
print("Reports:", REPORT.resolve())
print("Figures:", FIGURE.resolve())
print("=" * 85)
