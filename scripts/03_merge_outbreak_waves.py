from pathlib import Path
import pandas as pd

def merge_waves(in_csv: Path, out_csv: Path, max_gap: int = 7) -> pd.DataFrame:
    df = pd.read_csv(in_csv, dtype={"City": str})
    df["s"] = pd.to_datetime(df["Wave_Start_Origin"])
    df["e"] = pd.to_datetime(df["Wave_End_Origin"])
    df = df.sort_values(["City", "s"]).reset_index(drop=True)
    out = []
    for _, r in df.iterrows():
        if out and out[-1]["City"] == r["City"] and (r["s"] - out[-1]["e"]).days - 1 < max_gap:
            out[-1]["Wave_End_Origin"] = r["Wave_End_Origin"]
            out[-1]["e"] = r["e"]
        else:
            out.append(r.to_dict())
    res = pd.DataFrame(out).drop(columns=["s", "e"])
    res.to_csv(out_csv, index=False)
    return res

if __name__ == "__main__":
    r = Path(__file__).resolve().parents[1]
    res = merge_waves(r / "results/sensitivity/unmerged_per_wave_ew_2024_2025_gap0.csv", r / "results/metrics/frozen_per_wave_ew_2024_2025.csv")
    inc = res[res["Type"] == "Incident"]
    print(f"[波次合并] 总波数={len(res)}, M2新发提前={(inc['Lead_Days']>0).sum()}/{len(inc)}, 中位提前={inc['Lead_Days'].median():.1f}天")
