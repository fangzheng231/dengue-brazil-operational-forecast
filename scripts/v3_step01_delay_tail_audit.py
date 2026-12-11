from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


# ==========================================================
# V3 STEP 01
# Reporting-delay tail and right-truncation sensitivity audit
# ==========================================================

ROOT = Path(".")
DATA = ROOT / "data/interim"
REPORT = ROOT / "outputs/reports/v3"
FIGURE = ROOT / "outputs/figures/v3"

REPORT.mkdir(parents=True, exist_ok=True)
FIGURE.mkdir(parents=True, exist_ok=True)

EVENT_PATH = DATA / "clean_confirmed_events_2010_2023.parquet"
PANEL_PATH = DATA / "master_panel_8cities_2010_2023.parquet"

DAYS = [0, 1, 3, 7, 14, 21, 28, 35, 42, 49, 60, 90, 180, 365]

CITY_MAP = {
    "130260": "Manaus",
    "230440": "Fortaleza",
    "261160": "Recife",
    "310620": "Belo Horizonte",
    "330455": "Rio de Janeiro",
    "355030": "Sao Paulo",
    "520870": "Goiania",
    "530010": "Brasilia",
}

print("=" * 85)
print("V3 STEP 01: REPORTING DELAY TAIL AUDIT")
print("=" * 85)

# ----------------------------------------------------------
# 1. Load and validate event-level data
# ----------------------------------------------------------

df = pd.read_parquet(EVENT_PATH)

required = ["muni6", "onset_date", "notif_date", "is_lab"]

missing_cols = [c for c in required if c not in df.columns]

if missing_cols:
    raise ValueError(f"Missing columns: {missing_cols}")

df["muni6"] = df["muni6"].astype(str)
df["onset_date"] = pd.to_datetime(df["onset_date"], errors="coerce")
df["notif_date"] = pd.to_datetime(df["notif_date"], errors="coerce")

n_raw = len(df)

missing_dates = int(
    df[["onset_date", "notif_date"]].isna().any(axis=1).sum()
)

df = df.dropna(subset=["onset_date", "notif_date"]).copy()

df["delay"] = (
    df["notif_date"] - df["onset_date"]
).dt.days

n_negative = int((df["delay"] < 0).sum())

df = df.loc[df["delay"] >= 0].copy()

df["year"] = df["onset_date"].dt.year
df["city"] = df["muni6"].map(CITY_MAP).fillna(df["muni6"])

last_notification = df["notif_date"].max()

print("\n[1] DATA VALIDATION")
print("Original records:", f"{n_raw:,}")
print("Missing dates:", missing_dates)
print("Negative delays:", n_negative)
print("Valid records:", f"{len(df):,}")
print("Cities:", df["muni6"].nunique())
print("First onset:", df["onset_date"].min())
print("Last onset:", df["onset_date"].max())
print("Last observed notification:", last_notification)
print("Maximum observed delay:", df["delay"].max())

# ----------------------------------------------------------
# 2. Check consistency with the daily master panel
# ----------------------------------------------------------

panel = pd.read_parquet(PANEL_PATH)

panel["muni6"] = panel["muni6"].astype(str)
panel["date"] = pd.to_datetime(panel["date"]).dt.normalize()

events_daily = (
    df.groupby(["muni6", "onset_date"])
    .size()
    .rename("event_cases")
    .reset_index()
    .rename(columns={"onset_date": "date"})
)

if panel.duplicated(["muni6", "date"]).any():
    raise ValueError("Duplicate city-date keys in master panel")

check = panel[["muni6", "date", "cases"]].merge(
    events_daily,
    on=["muni6", "date"],
    how="outer",
    indicator=True,
    validate="one_to_one",
)

event_only = int((check["_merge"] == "right_only").sum())

check["cases"] = check["cases"].fillna(0)
check["event_cases"] = check["event_cases"].fillna(0)

check["difference"] = check["event_cases"] - check["cases"]

n_mismatch = int((check["difference"] != 0).sum())

print("\n[2] MASTER PANEL CONSISTENCY")
print("Event total:", int(check["event_cases"].sum()))
print("Panel total:", int(check["cases"].sum()))
print("Event-only city-days:", event_only)
print("Mismatched city-days:", n_mismatch)
print("Absolute count difference:",
      int(check["difference"].abs().sum()))

check.loc[check["difference"] != 0].to_csv(
    REPORT / "v3_panel_event_mismatches.csv",
    index=False,
    encoding="utf-8-sig",
)

# ----------------------------------------------------------
# 3. Statistical summary
# ----------------------------------------------------------

def summarize(data, group):
    x = data["delay"].to_numpy(dtype=np.int64)

    if len(x) == 0:
        return {"group": group, "n": 0}

    result = {
        "group": group,
        "n": len(x),
        "mean_delay": float(np.mean(x)),
        "sd_delay": float(np.std(x)),
        "max_delay": int(np.max(x)),
    }

    quantiles = {
        "p25": 0.25,
        "p50": 0.50,
        "p75": 0.75,
        "p90": 0.90,
        "p95": 0.95,
        "p99": 0.99,
        "p999": 0.999,
    }

    for name, q in quantiles.items():
        result[name] = int(
            np.quantile(x, q, method="inverted_cdf")
        )

    for d in DAYS:
        result[f"complete_{d}d_pct"] = float(
            np.mean(x <= d) * 100
        )

        result[f"tail_gt_{d}d_pct"] = float(
            np.mean(x > d) * 100
        )

        result[f"tail_gt_{d}d_n"] = int(
            np.sum(x > d)
        )

    return result


# ----------------------------------------------------------
# 4. Overall and right-truncation sensitivity cohorts
# ----------------------------------------------------------

cohorts = {
    "All_2010_2023": df,
    "Development_2010_2021": df.loc[df["year"] <= 2021],
    "Test_2022_2023": df.loc[df["year"] >= 2022],
    "Exclude_last_90d": df.loc[
        df["onset_date"] <=
        last_notification - pd.Timedelta(days=90)
    ],
    "Exclude_last_180d": df.loc[
        df["onset_date"] <=
        last_notification - pd.Timedelta(days=180)
    ],
    "Exclude_last_365d": df.loc[
        df["onset_date"] <=
        last_notification - pd.Timedelta(days=365)
    ],
}

overall = pd.DataFrame([
    summarize(sub, name)
    for name, sub in cohorts.items()
])

overall.to_csv(
    REPORT / "v3_delay_tail_overall.csv",
    index=False,
    encoding="utf-8-sig",
)

display_cols = [
    "group", "n", "p50", "p90", "p95",
    "p99", "p999", "max_delay",
]

print("\n[3] DELAY QUANTILES BY COHORT")
print(
    overall[display_cols].to_string(index=False)
)

tail_cols = [
    "group",
    "tail_gt_28d_pct",
    "tail_gt_35d_pct",
    "tail_gt_42d_pct",
    "tail_gt_60d_pct",
    "tail_gt_90d_pct",
]

print("\n[4] REPORTING DELAY TAIL (%)")
print(
    overall[tail_cols].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

# ----------------------------------------------------------
# 5. City-level statistics
# ----------------------------------------------------------

city_rows = []

for cohort_name in [
    "All_2010_2023",
    "Development_2010_2021",
    "Test_2022_2023",
]:
    sub = cohorts[cohort_name]

    for city, g in sub.groupby("city"):
        row = summarize(g, city)
        row["cohort"] = cohort_name
        city_rows.append(row)

city_stats = pd.DataFrame(city_rows)

city_stats.to_csv(
    REPORT / "v3_delay_tail_by_city.csv",
    index=False,
    encoding="utf-8-sig",
)

print("\n[5] CITY-LEVEL DEVELOPMENT PERIOD")

city_dev = city_stats.loc[
    city_stats["cohort"] == "Development_2010_2021"
]

print(
    city_dev[
        [
            "group", "n", "p50", "p95", "p99",
            "p999", "tail_gt_28d_pct",
            "tail_gt_60d_pct",
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

# ----------------------------------------------------------
# 6. Year-level statistics
# ----------------------------------------------------------

year_stats = pd.DataFrame([
    summarize(g, int(year))
    for year, g in df.groupby("year")
])

year_stats.to_csv(
    REPORT / "v3_delay_tail_by_year.csv",
    index=False,
    encoding="utf-8-sig",
)

print("\n[6] YEAR-LEVEL DELAY STATISTICS")

print(
    year_stats[
        [
            "group", "n", "p50", "p95",
            "p99", "tail_gt_28d_pct",
            "tail_gt_60d_pct",
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

# ----------------------------------------------------------
# 7. Empirical reporting completeness curves
# ----------------------------------------------------------

grid = np.arange(0, 366)

def completeness(data, grid):
    delays = np.sort(data["delay"].to_numpy())

    if len(delays) == 0:
        return np.full(len(grid), np.nan)

    return (
        np.searchsorted(delays, grid, side="right")
        / len(delays)
    )

curve_rows = []

for name, sub in cohorts.items():
    f = completeness(sub, grid)

    curve_rows.append(pd.DataFrame({
        "group": name,
        "delay_days": grid,
        "completeness": f,
        "tail_probability": 1.0 - f,
    }))

dev = cohorts["Development_2010_2021"]

for city, sub in dev.groupby("city"):
    f = completeness(sub, grid)

    curve_rows.append(pd.DataFrame({
        "group": f"Development_{city}",
        "delay_days": grid,
        "completeness": f,
        "tail_probability": 1.0 - f,
    }))

curves = pd.concat(curve_rows, ignore_index=True)

curves.to_csv(
    REPORT / "v3_delay_completeness.csv",
    index=False,
    encoding="utf-8-sig",
)

# ----------------------------------------------------------
# 8. Candidate maturity windows
# ----------------------------------------------------------

print("\n[7] CANDIDATE MATURITY WINDOWS")
print("Development period only; descriptive, not yet selected")

maturity_rows = []

for d in [28, 35, 42, 49, 60, 90, 180, 365]:

    pooled = float((dev["delay"] <= d).mean() * 100)

    city_f = (
        dev.assign(reported=dev["delay"] <= d)
        .groupby("city")["reported"]
        .mean() * 100
    )

    maturity_rows.append({
        "reporting_maturity_days": d,
        "forecast_horizon_days": 7,
        "calibration_embargo_days": 7 + d,
        "pooled_completeness_pct": pooled,
        "worst_city_completeness_pct": city_f.min(),
        "worst_city": city_f.idxmin(),
        "remaining_tail_pct": 100 - pooled,
    })

maturity = pd.DataFrame(maturity_rows)

maturity.to_csv(
    REPORT / "v3_maturity_candidates.csv",
    index=False,
    encoding="utf-8-sig",
)

print(
    maturity.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

# ----------------------------------------------------------
# 9. Study-end truncation diagnostic
# ----------------------------------------------------------

print("\n[8] STUDY-END TRUNCATION DIAGNOSTIC")

recent_rows = []

for year in [2021, 2022, 2023]:

    for month in [9, 10, 11, 12]:

        sub = df.loc[
            (df["year"] == year) &
            (df["onset_date"].dt.month == month)
        ]

        row = summarize(sub, f"{year}-{month:02d}")

        recent_rows.append(row)

recent = pd.DataFrame(recent_rows)

recent.to_csv(
    REPORT / "v3_study_end_truncation.csv",
    index=False,
    encoding="utf-8-sig",
)

print(
    recent[
        [
            "group", "n", "p50", "p95",
            "p99", "max_delay",
            "tail_gt_28d_pct",
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

# ----------------------------------------------------------
# 10. Publication-quality supplementary figure
# ----------------------------------------------------------

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

fig, axes = plt.subplots(
    2, 2,
    figsize=(11, 8),
    constrained_layout=True,
)

# Panel A: overall completeness

ax = axes[0, 0]

for name, label in [
    ("All_2010_2023", "All observed cases"),
    ("Development_2010_2021", "Development"),
    ("Test_2022_2023", "Test"),
    ("Exclude_last_180d", "Exclude final 180 days"),
]:
    f = completeness(cohorts[name], grid)

    ax.plot(grid, f * 100, label=label, lw=1.5)

ax.axvline(28, color="grey", ls="--", lw=1)
ax.axhline(99, color="grey", ls=":", lw=1)
ax.set_xlim(0, 90)
ax.set_ylim(0, 101)
ax.set_xlabel("Reporting delay (days)")
ax.set_ylabel("Observed completeness (%)")
ax.set_title("Empirical reporting completeness", loc="left")
ax.text(-0.06, 1.06, "A", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False, fontsize=8)

# Panel B: delay tail

ax = axes[0, 1]

for name, label in [
    ("Development_2010_2021", "Development"),
    ("Test_2022_2023", "Test"),
    ("Exclude_last_365d", "Exclude final 365 days"),
]:
    f = completeness(cohorts[name], grid)

    tail = (1.0 - f) * 100

    ax.plot(
        grid,
        np.where(tail > 0, tail, np.nan),
        label=label,
        lw=1.5,
    )

for d in [28, 60, 90]:
    ax.axvline(d, color="grey", ls=":", lw=0.8)

ax.set_yscale("log")
ax.set_xlim(0, 180)
ax.set_xlabel("Reporting delay (days)")
ax.set_ylabel("Cases reported later (%)")
ax.set_title("Reporting-delay tail", loc="left")
ax.text(-0.06, 1.06, "B", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False, fontsize=8)

# Panel C: city-level development completeness

ax = axes[1, 0]

for city, sub in dev.groupby("city"):

    f = completeness(sub, grid)

    ax.plot(grid, f * 100, label=city, lw=1.3)

ax.axvline(28, color="grey", ls="--", lw=1)
ax.axhline(99, color="grey", ls=":", lw=1)
ax.set_xlim(0, 90)
ax.set_ylim(0, 101)
ax.set_xlabel("Reporting delay (days)")
ax.set_ylabel("Observed completeness (%)")
ax.set_title("Between-city heterogeneity", loc="left")
ax.text(-0.06, 1.06, "C", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False, fontsize=7, ncol=2)

# Panel D: annual quantiles

ax = axes[1, 1]

years = year_stats["group"].astype(int)

for q, label in [
    ("p50", "Median"),
    ("p95", "95th percentile"),
    ("p99", "99th percentile"),
]:
    ax.plot(
        years,
        year_stats[q],
        marker="o",
        markersize=3,
        label=label,
    )

ax.axhline(28, color="grey", ls="--", lw=1)
ax.axvspan(2021.5, 2023.5, color="grey", alpha=0.10)
ax.set_xlabel("Onset year")
ax.set_ylabel("Reporting delay (days)")
ax.set_title("Temporal variation in delay", loc="left")
ax.text(-0.06, 1.06, "D", transform=ax.transAxes, fontsize=14, fontweight="bold", va="bottom", ha="right")
ax.legend(frameon=False, fontsize=8)

fig.savefig(
    FIGURE / "Fig_S1_Reporting_Delay_Tail.png",
    dpi=600,
    bbox_inches="tight",
)

fig.savefig(
    FIGURE / "Fig_S1_Reporting_Delay_Tail.pdf",
    bbox_inches="tight",
)

plt.close(fig)

# ----------------------------------------------------------
# 11. Save audit summary
# ----------------------------------------------------------

summary = [
    "V3 STEP 01: REPORTING DELAY TAIL AUDIT",
    "",
    f"Original records: {n_raw}",
    f"Valid records: {len(df)}",
    f"Missing dates: {missing_dates}",
    f"Negative delays: {n_negative}",
    f"Panel mismatched city-days: {n_mismatch}",
    f"Last observed notification: {last_notification}",
    "",
    "DELAY QUANTILES",
    overall[display_cols].to_string(index=False),
    "",
    "TAIL PROBABILITIES",
    overall[tail_cols].to_string(index=False),
    "",
    "MATURITY CANDIDATES",
    maturity.to_string(index=False),
    "",
    "LIMITATIONS",
    "Completeness is conditional on retained observed cases.",
    "The last notification is not a verified extraction date.",
    "Excluding recent onsets is a sensitivity analysis,",
    "not a formal correction for right truncation.",
    "Final classification availability cannot be established",
    "from notification dates alone.",
]

(REPORT / "v3_delay_tail_summary.txt").write_text(
    "\n".join(summary),
    encoding="utf-8",
)

print("\n" + "=" * 85)
print("V3 STEP 01 COMPLETED")
print("Reports:", REPORT.resolve())
print("Figures:", FIGURE.resolve())
print("=" * 85)
