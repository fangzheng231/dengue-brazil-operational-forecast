"""Evaluate 35-day embargoed Visible-U7 conformal intervals and causal DT_DIGITA stream models."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

def build_visible_u7(df: pd.DataFrame, pred_col: str, warm_days: int = 90) -> pd.DataFrame:
    out = df[["city_id", "city_name", "forecast_origin", "target_start", "target_end", "y_true", pred_col, "outbreak_threshold", "outbreak_label"]].copy()
    out["is_peak"] = (out["y_true"] > out["outbreak_threshold"]).astype(int)
    out["orig_dt"] = pd.to_datetime(out["forecast_origin"])
    out["end_dt"] = pd.to_datetime(out["target_end"])
    pooled_scores = []
    city_cache = {}
    for cid, g in out.groupby("city_id"):
        g = g.sort_values("orig_dt")
        mu = np.maximum(g[pred_col].values, 1.0)
        yt = g["y_true"].values
        alpha = float(np.clip(np.mean(np.maximum((yt[:warm_days] - mu[:warm_days])**2 - mu[:warm_days], 0) / (mu[:warm_days]**2)), 0.05, 1.5))
        sig = np.sqrt(mu + alpha * (mu ** 2))
        sc = np.abs(yt - mu) / sig
        pooled_scores.append(sc[:warm_days])
        city_cache[cid] = (g.index, g["orig_dt"].values, g["end_dt"].values, mu, sig, sc)
    warm_pool = np.concatenate(pooled_scores)
    lo_all, hi_all = np.zeros(len(out)), np.zeros(len(out))
    for cid, (idx, odt, edt, mu, sig, sc) in city_cache.items():
        lo, hi = np.zeros(len(mu)), np.zeros(len(mu))
        for i in range(len(mu)):
            vis = np.where((edt + np.timedelta64(35, "D")) <= odt[i])[0]
            pool = np.concatenate([warm_pool, sc[vis]]) if len(vis) > 0 else warm_pool
            q = float(np.quantile(pool, 0.95))
            lo[i] = max(0.0, mu[i] - q * sig[i])
            hi[i] = mu[i] + q * sig[i]
        lo_all[idx], hi_all[idx] = lo, hi
    out["u7_lo"], out["u7_hi"] = np.round(lo_all, 2), np.round(hi_all, 2)
    out["covered_95"] = ((out["y_true"] >= out["u7_lo"]) & (out["y_true"] <= out["u7_hi"])).astype(int)
    w = out["u7_hi"] - out["u7_lo"]
    out["winkler_95"] = np.round(w + 40.0 * np.maximum(out["u7_lo"] - out["y_true"], 0) + 40.0 * np.maximum(out["y_true"] - out["u7_hi"], 0), 2)
    return out.drop(columns=["orig_dt", "end_dt"])

def build_digita_stream(events_path: Path, d24: pd.DataFrame) -> pd.DataFrame:
    ev = pd.read_parquet(events_path)
    ev["muni6"] = ev["muni6"].astype(str)
    dig_lag = (ev["digit_date"] - ev["onset_date"]).dt.days.clip(0, 60)
    comp7 = np.array([(dig_lag <= d).mean() for d in range(7)]).mean()
    dates = pd.date_range("2010-01-01", "2025-12-31", freq="D")
    rows = []
    for cid in sorted(d24["city_id"].unique()):
        sub = ev[ev["muni6"] == cid]
        true_s = sub.groupby("onset_date").size().reindex(dates, fill_value=0).values.astype(float)
        fast_s = sub[(sub["digit_date"] - sub["onset_date"]).dt.days <= 7].groupby("onset_date").size().reindex(dates, fill_value=0).values.astype(float)
        y7 = pd.Series(true_s).shift(-1).rolling(7).sum().shift(-6).values
        x7 = pd.Series(fast_s).rolling(7).sum().values
        x14 = pd.Series(fast_s).rolling(14).sum().values
        doy = dates.dayofyear.values
        df_c = pd.DataFrame({
            "city_id": cid, "date": dates, "y7": y7, "x7": x7, "x14": x14,
            "nc7": x7 / max(comp7, 0.15), "sin1": np.sin(2 * np.pi * doy / 365.25), "cos1": np.cos(2 * np.pi * doy / 365.25),
        })
        rows.append(df_c)
    panel = pd.concat(rows, ignore_index=True)
    panel["city_code"] = panel["city_id"].astype("category").cat.codes
    feats = ["city_code", "x7", "x14", "nc7", "sin1", "cos1"]
    tr21 = panel[(panel["date"] >= "2010-02-01") & (panel["date"] <= "2021-12-24")].dropna(subset=["y7"])
    tr23 = panel[(panel["date"] >= "2010-02-01") & (panel["date"] <= "2023-12-24")].dropna(subset=["y7"])
    glm = Ridge(alpha=10.0).fit(tr21[feats], np.log1p(tr21["y7"]))
    m2 = HistGradientBoostingRegressor(loss="poisson", max_iter=120, max_depth=5, random_state=42).fit(tr21[feats], tr21["y7"])
    m4 = HistGradientBoostingRegressor(loss="poisson", max_iter=150, max_depth=6, random_state=7).fit(tr21[feats + ["x7"]], tr21["y7"])
    m2_ref = HistGradientBoostingRegressor(loss="poisson", max_iter=120, max_depth=5, random_state=42).fit(tr23[feats], tr23["y7"])
    te = panel[panel["date"] >= "2024-01-01"].copy()
    te["forecast_origin"] = te["date"].dt.strftime("%Y-%m-%d")
    te["digita_rt_7d_sum"] = np.round(te["x7"], 0).astype(int)
    te["pred_B1_digita"] = np.round(te["nc7"], 2)
    te["pred_NBGLM_digita"] = np.round(np.expm1(np.clip(glm.predict(te[feats]), 0, 14)), 2)
    te["pred_M2_digita"] = np.round(np.maximum(0.0, m2.predict(te[feats])), 2)
    te["pred_M4_digita"] = np.round(np.maximum(0.0, m4.predict(te[feats + ["x7"]])), 2)
    te["pred_M2_refit_digita"] = np.round(np.maximum(0.0, m2_ref.predict(te[feats])), 2)
    cols = ["city_id", "forecast_origin", "digita_rt_7d_sum", "pred_B1_digita", "pred_NBGLM_digita", "pred_M2_digita", "pred_M4_digita", "pred_M2_refit_digita"]
    out = d24[["city_id", "city_name", "forecast_origin", "target_start", "target_end", "y_true", "rt_7d_sum", "outbreak_threshold", "outbreak_label"]].merge(te[cols], on=["city_id", "forecast_origin"])
    out["surveillance_stream"] = "DT_DIGITA"
    return out

def run_all(events_path=Path("data/interim/clean_confirmed_events_2010_2025.parquet"), pred_dir=Path("results/predictions")):
    d22 = pd.read_csv(pred_dir / "predictions_2022_2023_notification.csv", dtype={"city_id": str})
    d24 = pd.read_csv(pred_dir / "predictions_2024_2025_notification.csv", dtype={"city_id": str})
    u22 = build_visible_u7(d22, "pred_M2_DelayAware_XGB")
    u24 = build_visible_u7(d24, "pred_M2_21")
    u22.to_csv(pred_dir / "predictions_visible_u7_2022_2023.csv", index=False)
    u24.to_csv(pred_dir / "predictions_visible_u7_2024_2025.csv", index=False)
    dig = build_digita_stream(events_path, d24)
    dig.to_csv(pred_dir / "predictions_2024_2025_digitization.csv", index=False)
    return u22, u24, dig

if __name__ == "__main__":
    u22, u24, dig = run_all()
    print("U7 2022-23 All/Peak/Winkler:", round(u22["covered_95"].mean()*100, 2), round(u22.loc[u22["is_peak"]==1, "covered_95"].mean()*100, 2), round(u22["winkler_95"].mean(), 1))
    print("U7 2024-25 All/Peak/Winkler:", round(u24["covered_95"].mean()*100, 2), round(u24.loc[u24["is_peak"]==1, "covered_95"].mean()*100, 2), round(u24["winkler_95"].mean(), 1))
