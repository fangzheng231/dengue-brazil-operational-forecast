from pathlib import Path
import requests
import pandas as pd

CITIES_7 = {
    "1302603": "Manaus",
    "2304400": "Fortaleza",
    "2611606": "Recife",
    "3106200": "Belo Horizonte",
    "3304557": "Rio de Janeiro",
    "3550308": "Sao Paulo",
    "5208707": "Goiania",
    "5300108": "Brasilia",
}

codes_str = ",".join(CITIES_7.keys())
records = []

def fetch_ibge(url: str, label: str) -> None:
    print(f"正在拉取 {label} ...")
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    data = r.json()
    series_list = data[0]["resultados"][0]["series"]
    for item in series_list:
        muni7 = str(item["localidade"]["id"])
        for yr, val in item["serie"].items():
            if val not in (None, "", "-", "..."):
                records.append({
                    "muni7": muni7,
                    "muni6": muni7[:6],
                    "city": CITIES_7.get(muni7, muni7),
                    "year": int(yr),
                    "population": int(float(val)),
                })

# 1. 2010 普查 (表 202, 变量 93, 总体)
fetch_ibge(
    f"https://servicodados.ibge.gov.br/api/v3/agregados/202/periodos/2010/variaveis/93?localidades=N6[{codes_str}]&classificacao=2[0]|1[0]",
    "IBGE 2010 人口普查"
)

# 2. 2011-2021 与 2024 年度估算 (表 6579, 变量 9324)
est_years = "|".join([str(y) for y in range(2011, 2022)] + ["2024"])
fetch_ibge(
    f"https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/{est_years}/variaveis/9324?localidades=N6[{codes_str}]",
    "IBGE 2011-2021 & 2024 年度估算"
)

# 3. 2022 普查 (表 4709, 变量 93)
fetch_ibge(
    f"https://servicodados.ibge.gov.br/api/v3/agregados/4709/periodos/2022/variaveis/93?localidades=N6[{codes_str}]",
    "IBGE 2022 人口普查"
)

df = pd.DataFrame(records).drop_duplicates(subset=["muni6", "year"])

# 为缺失的 2023 年按 2022 与 2024 线性插值
pivot = df.pivot(index="year", columns="muni6", values="population").reindex(range(2010, 2025))
pivot = pivot.interpolate(method="linear").round().astype(int)
pivot_2010_2023 = pivot.loc[2010:2023]

print("\n=== 8 城 × 14 年官方人口矩阵（2010–2023）===")
print(pivot_2010_2023.to_string())

out_long = (
    pivot_2010_2023.reset_index()
    .melt(id_vars="year", var_name="muni6", value_name="population")
    .sort_values(["muni6", "year"])
    .reset_index(drop=True)
)
out_dir = Path("data/interim")
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "population_8cities_2010_2023.parquet"
out_long.to_parquet(out_path, index=False)
print(f"\n完成！已保存至 {out_path}")
