import time
from pathlib import Path
import requests
import pandas as pd

CITIES_META = {
    "130260": {"city": "Manaus",         "lat": -3.1190, "lon": -60.0217, "tz": "America/Manaus"},
    "230440": {"city": "Fortaleza",      "lat": -3.7319, "lon": -38.5267, "tz": "America/Fortaleza"},
    "261160": {"city": "Recife",         "lat": -8.0476, "lon": -34.8770, "tz": "America/Recife"},
    "310620": {"city": "Belo Horizonte", "lat": -19.9167, "lon": -43.9345, "tz": "America/Sao_Paulo"},
    "330455": {"city": "Rio de Janeiro", "lat": -22.9068, "lon": -43.1729, "tz": "America/Sao_Paulo"},
    "355030": {"city": "Sao Paulo",      "lat": -23.5505, "lon": -46.6333, "tz": "America/Sao_Paulo"},
    "520870": {"city": "Goiania",        "lat": -16.6869, "lon": -49.2648, "tz": "America/Sao_Paulo"},
    "530010": {"city": "Brasilia",       "lat": -15.7939, "lon": -47.8828, "tz": "America/Sao_Paulo"},
}

URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARS = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "relative_humidity_2m_mean",
    "precipitation_sum",
]

cache_dir = Path("data/raw/weather_city")
cache_dir.mkdir(parents=True, exist_ok=True)
weather_frames = []

for muni6, meta in CITIES_META.items():
    cache_file = cache_dir / f"weather_{muni6}.parquet"
    if cache_file.exists():
        print(f"[{meta['city']}] 读取本地缓存...")
        weather_frames.append(pd.read_parquet(cache_file))
        continue

    params = {
        "latitude": meta["lat"],
        "longitude": meta["lon"],
        "start_date": "2009-12-01",
        "end_date": "2023-12-31",
        "daily": ",".join(DAILY_VARS),
        "models": "era5_land",
        "cell_selection": "land",
        "timezone": meta["tz"],
    }

    for attempt in range(1, 6):
        print(f"正在拉取 {meta['city']} ({muni6}) (第 {attempt} 次尝试)...")
        r = requests.get(URL, params=params, timeout=60)
        if r.status_code == 429:
            print("  触发每分钟配额限制 (429)，等待 65 秒后自动重试...")
            time.sleep(65)
            continue
        r.raise_for_status()
        payload = r.json()
        if payload.get("error"):
            raise RuntimeError(f"{meta['city']} API 返回错误: {payload}")

        d = payload["daily"]
        wdf = pd.DataFrame({
            "muni6": muni6,
            "date": pd.to_datetime(d["time"]).normalize(),
            "tmean": d["temperature_2m_mean"],
            "tmax": d["temperature_2m_max"],
            "tmin": d["temperature_2m_min"],
            "humidity": d["relative_humidity_2m_mean"],
            "precipitation": d["precipitation_sum"],
        })
        wdf.to_parquet(cache_file, index=False)
        weather_frames.append(wdf)
        print(f"  [{meta['city']}] 已缓存 ({len(wdf)} 天)")
        time.sleep(12)  # 主动降速，减少触发 429
        break
    else:
        raise RuntimeError(f"{meta['city']} 多次重试仍失败，请稍后重跑续传。")

weather = pd.concat(weather_frames, ignore_index=True)
out_dir = Path("data/interim")
weather.to_parquet(out_dir / "weather_era5land_8cities_2009_2023.parquet", index=False)

# 合并病例、人口与气象为统一基准面板 (2010-01-01 至 2023-12-31)
cases = pd.read_parquet(out_dir / "daily_cases_8cities_2010_2023.parquet")
pop = pd.read_parquet(out_dir / "population_8cities_2010_2023.parquet")

cases["date"] = pd.to_datetime(cases["date"]).dt.normalize()
cases["year"] = cases["date"].dt.year

panel = (
    cases
    .merge(pop, on=["muni6", "year"], how="left")
    .merge(weather, on=["muni6", "date"], how="left")
    .sort_values(["muni6", "date"])
    .reset_index(drop=True)
)
panel["city"] = panel["muni6"].map(lambda c: CITIES_META[c]["city"])
panel["incidence_100k"] = panel["cases"] / panel["population"] * 100000.0

print("\n=== 1. 基准面板形状与各列缺失率 ===")
print(f"面板行数: {len(panel):,} (预期 40,904)")
print(panel.isna().mean().round(4))

print("\n=== 2. 8 城气候与发病基线摘要（Table 1 雏形）===")
summary = (
    panel.groupby(["muni6", "city"], as_index=False)
    .agg(
        total_cases=("cases", "sum"),
        mean_daily_cases=("cases", "mean"),
        max_daily_cases=("cases", "max"),
        mean_tmean=("tmean", "mean"),
        mean_humidity=("humidity", "mean"),
        annual_precip_mm=("precipitation", lambda s: s.sum() / 14.0),
    )
)
print(summary.round(2).to_string(index=False))

panel_out = out_dir / "master_panel_8cities_2010_2023.parquet"
panel.to_parquet(panel_out, index=False)
print(f"\n完成！统一基准面板已保存至 {panel_out}")
