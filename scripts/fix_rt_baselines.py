from pathlib import Path
import numpy as np
import pandas as pd

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rng = np.random.default_rng(2026)

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def mae_fn(yt, yp):
    return float(np.mean(np.abs(yt - yp)))

def paired_block_boot(df_eval, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_eval))
    city_blocks = [
        [np.asarray(idx)[i:i+block_len] for i in range(0, len(idx), block_len)]
        for _, idx in df_eval.groupby("muni6").groups.items()
    ]
    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = [blocks[k] for blocks in city_blocks for k in rng.integers(0, len(blocks), size=len(blocks))]
        vals[b] = float(stat_fn(df_eval.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_val = max(float(2.0 * min(np.mean(vals <= 0.0), np.mean(vals >= 0.0))), 1.0 / (B + 1.0))
    return obs, float(lo), float(hi), p_val

feat_df = pd.read_parquet(proc_dir / "features_v2_nowcast.parquet")
feat_df["date"] = pd.to_datetime(feat_df["date"])
feat_df["muni6"] = feat_df["muni6"].astype(str)

m_df = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet")
m_df["date"] = pd.to_datetime(m_df["date"])
m_df["muni6"] = m_df["muni6"].astype(str)

pop_col = next(c for c in feat_df.columns if c.lower() in ("pop", "population", "pop_est", "pop_2022"))
rt_nc_cols = [c for c in feat_df.columns if any(k in c.lower() for k in ("rt_", "nowcast", "trunc"))]
print("Available RT/Nowcast columns:", rt_nc_cols)

# 1. 还原过去 7 天右截断病例数 (Raw RT Persistence)
if "rt_cases_7d" in feat_df.columns:
    feat_df["pred_RT_Persist"] = feat_df["rt_cases_7d"].values
elif "rt_7d_sum" in feat_df.columns:
    feat_df["pred_RT_Persist"] = feat_df["rt_7d_sum"].values
elif "rt_7d_inc" in feat_df.columns:
    feat_df["pred_RT_Persist"] = feat_df["rt_7d_inc"].values * feat_df[pop_col].values / 100000.0
else:
    c_rt = next(c for c in rt_nc_cols if "rt_" in c.lower() and "7d" in c.lower() and "growth" not in c.lower() and "ratio" not in c.lower())
    scale = (feat_df[pop_col].values / 100000.0) if "inc" in c_rt.lower() else 1.0
    feat_df["pred_RT_Persist"] = feat_df[c_rt].values * scale
    print(f"  Using {c_rt} (inc_scale={'yes' if 'inc' in c_rt.lower() else 'no'}) for RT Persistence")

# 2. 还原过去 7 天贝叶斯现报病例数 (Nowcast-Adjusted Persistence)
if "nowcast_7d_sum" in feat_df.columns:
    feat_df["pred_Adj_Persist"] = feat_df["nowcast_7d_sum"].values
elif "nowcast_7d_inc" in feat_df.columns:
    feat_df["pred_Adj_Persist"] = feat_df["nowcast_7d_inc"].values * feat_df[pop_col].values / 100000.0
else:
    c_nc = next(c for c in rt_nc_cols if "nowcast" in c.lower() and "7d" in c.lower() and "lo" not in c.lower() and "hi" not in c.lower())
    scale = (feat_df[pop_col].values / 100000.0) if "inc" in c_nc.lower() else 1.0
    feat_df["pred_Adj_Persist"] = feat_df[c_nc].values * scale

base_df = m_df.merge(
    feat_df[["muni6", "date", "pred_RT_Persist", "pred_Adj_Persist"]],
    on=["muni6", "date"], how="inner"
).sort_values(["muni6", "date"]).reset_index(drop=True)

base_df["pred_RT_Persist"]  = np.maximum(base_df["pred_RT_Persist"].values.astype(float), 0.0)
base_df["pred_Adj_Persist"] = np.maximum(base_df["pred_Adj_Persist"].values.astype(float), 0.0)

b_rows = []
for name, col in [
    ("Real-Time 7-Day Persistence (Raw RT)", "pred_RT_Persist"),
    ("Nowcast-Adjusted 7-Day Persistence", "pred_Adj_Persist"),
    ("M1: Naive Deployment (Settled XGB)", "pred_M1_Naive_Deployment"),
    ("M3: Plug-in Bayes Nowcast + Settled XGB", "pred_M3_BayesNowcast_SettledXGB"),
    ("M2: Delay-Aware XGBoost", "pred_M2_DelayAware_XGB"),
]:
    yt, yp = base_df["target_7d_sum"].values, base_df[col].values
    w_o, w_l, w_h, _ = paired_block_boot(base_df, lambda d, c=col: wape_fn(d["target_7d_sum"].values, d[c].values))
    m_pk = base_df["phase"].values == "peak"
    b_rows.append({
        "Model": name,
        "MAE": round(mae_fn(yt, yp), 2),
        "Micro_WAPE(95%CI)": f"{w_o:.2f}% ({w_l:.2f}–{w_h:.2f})",
        "Bias": round(float(np.mean(yp - yt)), 2),
        "Peak_WAPE(%)": round(wape_fn(yt[m_pk], yp[m_pk]), 2),
    })

b_res = pd.DataFrame(b_rows)
b_res.to_csv(rep_dir / "v4_1_realtime_baselines.csv", index=False)
print("\n=== [V4.1 Exp 1 Corrected] 实时业务基线对照 ===")
print(b_res.to_string(index=False))

for lbl, col in [("M2 - RT_Persist", "pred_RT_Persist"), ("M2 - Adj_Persist", "pred_Adj_Persist")]:
    dw, l, h, p = paired_block_boot(base_df, lambda d, c=col: wape_fn(d["target_7d_sum"].values, d["pred_M2_DelayAware_XGB"].values) - wape_fn(d["target_7d_sum"].values, d[c].values))
    print(f"  Paired Micro-WAPE Diff ({lbl}): {dw:+.2f} pp (95% CI: {l:+.2f} to {h:+.2f}, p_raw={p:.4f})")
