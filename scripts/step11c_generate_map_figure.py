import json
from pathlib import Path
import requests
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "font.size": 9,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

# 与 Figure 1-5 统一的色盲友好配色
CLIMATE_COLORS = {
    "Tropical Rainforest / Monsoon (Af, Am)": "#009E73",
    "Tropical Savanna / Dry-Summer (Aw, As)": "#E69F00",
    "Humid Subtropical (Cwa, Cfa)":           "#0072B2",
}

CITIES = [
    {"muni6": "130260", "city": "Manaus",         "koppen": "Af",  "lat": -3.1190,  "lon": -60.0217, "group": "Tropical Rainforest / Monsoon (Af, Am)", "dx": -1.0, "dy":  3.2, "ha": "center"},
    {"muni6": "230440", "city": "Fortaleza",      "koppen": "As",  "lat": -3.7319,  "lon": -38.5267, "group": "Tropical Savanna / Dry-Summer (Aw, As)", "dx":  2.2, "dy":  2.6, "ha": "left"},
    {"muni6": "261160", "city": "Recife",         "koppen": "Am",  "lat": -8.0476,  "lon": -34.8770, "group": "Tropical Rainforest / Monsoon (Af, Am)", "dx":  2.2, "dy": -0.6, "ha": "left"},
    {"muni6": "310620", "city": "Belo Horizonte", "koppen": "Cwa", "lat": -19.9167, "lon": -43.9345, "group": "Humid Subtropical (Cwa, Cfa)",           "dx":  3.8, "dy":  1.5, "ha": "left"},
    {"muni6": "330455", "city": "Rio de Janeiro", "koppen": "Aw",  "lat": -22.9068, "lon": -43.1729, "group": "Tropical Savanna / Dry-Summer (Aw, As)", "dx":  3.2, "dy": -2.2, "ha": "left"},
    {"muni6": "355030", "city": "São Paulo",      "koppen": "Cfa", "lat": -23.5505, "lon": -46.6333, "group": "Humid Subtropical (Cwa, Cfa)",           "dx": -1.5, "dy": -4.2, "ha": "right"},
    {"muni6": "520870", "city": "Goiânia",        "koppen": "Aw",  "lat": -16.6869, "lon": -49.2648, "group": "Tropical Savanna / Dry-Summer (Aw, As)", "dx": -5.5, "dy": -1.8, "ha": "right"},
    {"muni6": "530010", "city": "Brasília",       "koppen": "Aw",  "lat": -15.7939, "lon": -47.8828, "group": "Tropical Savanna / Dry-Summer (Aw, As)", "dx": -4.2, "dy":  3.2, "ha": "right"},
]

# 1. 下载并缓存 IBGE 官方巴西 27 州矢量边界
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)
geojson_path = raw_dir / "brazil_states_ibge.geojson"

if not geojson_path.exists():
    print("正在从 IBGE 官方接口拉取巴西 27 州矢量边界...")
    url = "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    geojson_path.write_text(r.text, encoding="utf-8")

geo = json.loads(geojson_path.read_text(encoding="utf-8"))

# 2. 读取 Table 1 真实病例与气象基线
t1 = pd.read_csv("outputs/reports/table1_baseline.csv", dtype={"muni6": str})
meta_df = pd.DataFrame(CITIES).merge(t1[["muni6", "total_cases", "mean_daily_inc100k", "mean_tmean", "annual_precip_mm"]], on="muni6", how="left")

# 3. 绘图
fig, ax = plt.subplots(figsize=(9.2, 8.6), facecolor="white")

# 绘制巴西各州多边形
patches = []
for feat in geo["features"]:
    geom = feat["geometry"]
    if geom["type"] == "Polygon":
        for ring in geom["coordinates"]:
            patches.append(Polygon(ring, closed=True))
    elif geom["type"] == "MultiPolygon":
        for poly in geom["coordinates"]:
            for ring in poly:
                patches.append(Polygon(ring, closed=True))

pc = PatchCollection(patches, facecolor="#F3F4F6", edgecolor="#B0B8C1", linewidths=0.7, zorder=1)
ax.add_collection(pc)

# 绘制 8 城气泡（面积与累计病例成正比）
for _, row in meta_df.iterrows():
    col = CLIMATE_COLORS[row["group"]]
    size = 90 + (row["total_cases"] / meta_df["total_cases"].max()) * 520
    ax.scatter(row["lon"], row["lat"], s=size, color=col, edgecolor="#1F2933", linewidth=1.1, alpha=0.88, zorder=4)

    # 标注文字与引线
    lbl = f"{row['city']} ({row['koppen']})\n{row['total_cases']/1000:.0f}k cases | {row['mean_tmean']:.1f}°C"
    ax.annotate(
        lbl,
        xy=(row["lon"], row["lat"]),
        xytext=(row["lon"] + row["dx"], row["lat"] + row["dy"]),
        ha=row["ha"], va="center",
        fontsize=7.8, fontweight="bold", color="#1F2933",
        bbox=dict(boxstyle="round,pad=0.28", fc="white", ec=col, lw=0.9, alpha=0.92),
        arrowprops=dict(arrowstyle="-", color="#555555", lw=0.9, shrinkA=0, shrinkB=5),
        zorder=5
    )

# 经纬网与坐标范围
ax.set_xlim(-75.5, -28.0)
ax.set_ylim(-35.0, 7.0)
ax.set_aspect("equal")
ax.set_xticks([-70, -60, -50, -40, -30])
ax.set_xticklabels(["70°W", "60°W", "50°W", "40°W", "30°W"])
ax.set_yticks([-30, -20, -10, 0])
ax.set_yticklabels(["30°S", "20°S", "10°S", "0°"])
ax.grid(True, linestyle="--", alpha=0.3, color="#999999", zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

# 指北针
ax.annotate("N", xy=(-72.5, 4.8), xytext=(-72.5, 1.5),
            ha="center", va="center", fontsize=11, fontweight="bold", color="#1F2933",
            arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.5", color="#1F2933", lw=1.5),
            zorder=6)

# 图例 1：气候带颜色（左下）
clim_handles = [
    plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markeredgecolor="#1F2933",
               markersize=8, label=k)
    for k, c in CLIMATE_COLORS.items()
]
leg1 = ax.legend(handles=clim_handles, title="Köppen Climate Zone", title_fontsize=8.2,
                 loc="lower left", frameon=True, facecolor="white", edgecolor="#D0D7DE", fontsize=7.6)
ax.add_artist(leg1)

# 图例 2：气泡大小（右下）
size_vals = [100000, 250000, 450000]
size_handles = [
    plt.scatter([], [], s=90 + (v / meta_df["total_cases"].max()) * 520,
                color="#CCCCCC", edgecolor="#1F2933", linewidth=1.0, label=f"{v//1000}k cases")
    for v in size_vals
]
ax.legend(handles=size_handles, title="2010–2023 Confirmed Cases", title_fontsize=8.2,
          loc="lower right", frameon=True, facecolor="white", edgecolor="#D0D7DE",
          fontsize=7.6, labelspacing=1.2, borderpad=0.8)

ax.set_title("Spatial Distribution & Dengue Burden Across 8 Representative Brazilian Cities (2010–2023)",
             fontsize=10.5, fontweight="bold", loc="left", pad=10)

fig_dir = Path("outputs/figures")
fig_dir.mkdir(parents=True, exist_ok=True)
png_out = fig_dir / "Figure_Map_8cities_Brazil.png"
pdf_out = fig_dir / "Figure_Map_8cities_Brazil.pdf"
fig.savefig(png_out, dpi=300)
fig.savefig(pdf_out)
plt.close(fig)
print(f"完成！巴西 8 城地图已保存至:\n  {png_out}\n  {pdf_out}")
