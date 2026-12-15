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
cache_dir = Path("data/raw/precip_era5_city")
cache_dir.mkdir(parents=True, exist_ok=True)
precip_frames = []

for muni6, meta in CITIES_META.items():
    cache_file = cache_dir / f"precip_{muni6}.parquet"
    if cache_file.exists():
        print(f"[{meta['city']}] 读取降水缓存...")
        precip_frames.append(pd.read_parquet(cache_file))
        continue

    params = {
        "latitude": meta["lat"],
        "longitude": meta["lon"],
        "start_date": "2009-12-01",
        "end_date": "2023-12-31",
        "daily": "precipitation_sum",
        "models": "era5",
        "cell_selection": "land",
        "timezone": meta["tz"],
    }

    for attempt in range(1, 6):
        print(f"正在拉取 {meta['city']} ({muni6}) ERA5 日降水量 (第 {attempt} 次)...")
        r = requests.get(URL, params=params, timeout=60)
        if r.status_code == 429:
            print("  触发配额限制 (429)，等待 65 秒后重试...")
            time.sleep(65)
            continue
        r.raise_for_status()
        payload = r.json()
        if payload.get("error"):
            raise RuntimeError(f"{meta['city']} API 返回错误: {payload}")

        d = payload["daily"]
        pdf = pd.DataFrame({
            "muni6": muni6,
            "date": pd.to_datetime(d["time"]).normalize(),
            "precipitation": d["precipitation_sum"],
        })
        pdf.to_parquet(cache_file, index=False)
        precip_frames.append(pdf)
        print(f"  [{meta['city']}] 完成，缺失天数: {int(pdf['precipitation'].isna().sum())}")
        time.sleep(8)
        break
    else:
        raise RuntimeError(f"{meta['city']} 多次重试仍失败，请稍后重跑。")

precip_all = pd.concat(precip_frames, ignore_index=True)

# 1. 更新 2009-2023 完整气象缓冲表（含 2009-12 用于滞后特征）
out_dir = Path("data/interim")
w_path = out_dir / "weather_era5land_8cities_2009_2023.parquet"
w = pd.read_parquet(w_path).drop(columns=["precipitation"])
w = w.merge(precip_all, on=["muni6", "date"], how="left")
w.to_parquet(w_path, index=False)

# 2. 更新 2010-2023 统一基准面板
p_path = out_dir / "master_panel_8cities_2010_2023.parquet"
panel = pd.read_parquet(p_path).drop(columns=["precipitation"])
panel = panel.merge(precip_all, on=["muni6", "date"], how="left")
panel.to_parquet(p_path, index=False)

print("\n=== 1. 更新后各列缺失率 ===")
print(panel.isna().mean().round(4))

print("\n=== 2. 8 城年均降水量核查（mm/年）===")
summary = (
    panel.groupby(["muni6", "city"], as_index=False)
    .agg(
        mean_tmean=("tmean", "mean"),
        mean_humidity=("humidity", "mean"),
        annual_precip_mm=("precipitation", lambda s: s.sum() / 14.0),
        max_daily_precip=("precipitation", "max"),
    )
)
print(summary.round(2).to_string(index=False))
print(f"\n完成！已更新 {p_path}")
