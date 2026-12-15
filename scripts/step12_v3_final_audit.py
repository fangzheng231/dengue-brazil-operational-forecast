from pathlib import Path
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

in_dir   = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2026)

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def paired_block_boot_city_stratified(df_eval, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_eval))
    city_blocks = []
    for _, idx in df_eval.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        blocks = [idx[i:i+block_len] for i in range(0, len(idx), block_len)]
        city_blocks.append(blocks)

    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = []
        for blocks in city_blocks:
            n_b = len(blocks)
            pick = rng.integers(0, n_b, size=n_b)
            sel.extend([blocks[k] for k in pick])
        vals[b] = float(stat_fn(df_eval.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_val = float(2.0 * min(np.mean(vals <= 0.0), np.mean(vals >= 0.0)))
    p_val = max(p_val, 1.0 / (B + 1.0))
    return obs, float(lo), float(hi), p_val

def paired_block_boot_single_city(df_city, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_city))
    n = len(df_city)
    blocks = [np.arange(i, min(i + block_len, n)) for i in range(0, n, block_len)]
    n_b = len(blocks)
    vals = np.empty(B, dtype=float)
    for b in range(B):
        pick = rng.integers(0, n_b, size=n_b)
        vals[b] = float(stat_fn(df_city.iloc[np.concatenate([blocks[k] for k in pick])]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return obs, float(lo), float(hi)

u_int = pd.read_parquet(proc_dir / "v2_u0_u4_intervals.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
q95_init = float(np.median((u_int["u0_hi"] - u_int["y_hat_pois"]) / np.sqrt(np.maximum(u_int["y_hat_pois"], 10.0))))
s_te = np.abs(u_int["target_7d_sum"].values - u_int["y_hat_pois"].values) / np.sqrt(np.maximum(u_int["y_hat_pois"].values, 10.0))

mat_rows = []
for emb_d in [7, 35, 42, 60]:
    lo_arr = np.zeros(len(u_int))
    hi_arr = np.zeros(len(u_int))
    for _, idx in u_int.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        buf = [q95_init] * 90
        for pos, i in enumerate(idx):
            if pos >= emb_d:
                buf.append(float(s_te[idx[pos - emb_d]]))
            ql = float(np.quantile(buf[-90:], 0.95))
            rad = ql * np.sqrt(max(u_int["y_hat_pois"].iloc[i], 10.0))
            lo_arr[i] = max(u_int["y_hat_pois"].iloc[i] - rad, 0.0)
            hi_arr[i] = u_int["y_hat_pois"].iloc[i] + rad
    u_int[f"u3_e{emb_d}_lo"] = lo_arr
    u_int[f"u3_e{emb_d}_hi"] = hi_arr

    yt = u_int["target_7d_sum"].values
    cov_all = float(np.mean((yt >= lo_arr) & (yt <= hi_arr)) * 100.0)
    m_pk = u_int["phase"].values == "peak"
    cov_pk = float(np.mean((yt[m_pk] >= lo_arr[m_pk]) & (yt[m_pk] <= hi_arr[m_pk])) * 100.0)
    w_mean = float(np.mean(hi_arr - lo_arr))
    w_med  = float(np.median(hi_arr - lo_arr))
    wink   = float(np.mean(winkler_vec(yt, lo_arr, hi_arr)))
    mat_rows.append({
        "Maturity_Embargo": f"{emb_d}d",
        "All_Cov(%)": cov_all,
        "Peak_Cov(%)": cov_pk,
        "Mean_Width": w_mean,
        "Median_Width": w_med,
        "Winkler_95": wink,
    })

pd.DataFrame(mat_rows).to_csv(rep_dir / "v3_maturity_sensitivity.csv", index=False)

win_rows = []
for win_len in [30, 60, 90, 120]:
    lo_arr = np.zeros(len(u_int))
    hi_arr = np.zeros(len(u_int))
    for _, idx in u_int.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        buf = [q95_init] * win_len
        for pos, i in enumerate(idx):
            if pos >= 35:
                buf.append(float(s_te[idx[pos - 35]]))
            ql = float(np.quantile(buf[-win_len:], 0.95))
            rad = ql * np.sqrt(max(u_int["y_hat_pois"].iloc[i], 10.0))
            lo_arr[i] = max(u_int["y_hat_pois"].iloc[i] - rad, 0.0)
            hi_arr[i] = u_int["y_hat_pois"].iloc[i] + rad
    yt = u_int["target_7d_sum"].values
    cov_all = float(np.mean((yt >= lo_arr) & (yt <= hi_arr)) * 100.0)
    m_pk = u_int["phase"].values == "peak"
    cov_pk = float(np.mean((yt[m_pk] >= lo_arr[m_pk]) & (yt[m_pk] <= hi_arr[m_pk])) * 100.0)
    w_mean = float(np.mean(hi_arr - lo_arr))
    w_med  = float(np.median(hi_arr - lo_arr))
    wink   = float(np.mean(winkler_vec(yt, lo_arr, hi_arr)))
    win_rows.append({
        "Window_Days": win_len,
        "All_Cov(%)": cov_all,
        "Peak_Cov(%)": cov_pk,
        "Mean_Width": w_mean,
        "Median_Width": w_med,
        "Winkler_95": wink,
    })

pd.DataFrame(win_rows).to_csv(rep_dir / "v3_window_sensitivity_35d.csv", index=False)

pk_df = u_int[u_int["phase"] == "peak"].reset_index(drop=True)
d_pk35, l_pk35, h_pk35, p_pk35 = paired_block_boot_city_stratified(
    pk_df,
    lambda d: float(
        np.mean((d["target_7d_sum"] >= d["u3_e35_lo"]) & (d["target_7d_sum"] <= d["u3_e35_hi"])) * 100.0
        - np.mean((d["target_7d_sum"] >= d["u0_lo"]) & (d["target_7d_sum"] <= d["u0_hi"])) * 100.0
    )
)

loco_p = pd.read_parquet(proc_dir / "v2_loco_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
d_zs_in, l_zs_in, h_zs_in, p_zs_in = paired_block_boot_city_stratified(
    loco_p,
    lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values) - wape_fn(d["target_7d_sum"].values, d["pred_indomain"].values)
)
d_fs_zs, l_fs_zs, h_fs_zs, p_fs_zs = paired_block_boot_city_stratified(
    loco_p,
    lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_fs"].values) - wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values)
)
sp_df = loco_p[loco_p["city"].str.lower().str.contains("sao paulo|paulo")].reset_index(drop=True)
sp_o, sp_l, sp_h = paired_block_boot_single_city(
    sp_df,
    lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_fs"].values) - wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values)
)

paired_rows = [
    {"Pair": "U3(35d) - U0 Peak Coverage (pp)", "Diff": d_pk35, "CI_Low": l_pk35, "CI_High": h_pk35, "p_raw": p_pk35},
    {"Pair": "LOCO Zero-Shot - In-Domain Micro-WAPE (pp)", "Diff": d_zs_in, "CI_Low": l_zs_in, "CI_High": h_zs_in, "p_raw": p_zs_in},
    {"Pair": "LOCO Few-Shot(1yr) - Zero-Shot Micro-WAPE (pp)", "Diff": d_fs_zs, "CI_Low": l_fs_zs, "CI_High": h_fs_zs, "p_raw": p_fs_zs},
    {"Pair": "Sao Paulo Few-Shot(1yr) - Zero-Shot WAPE (pp)", "Diff": sp_o, "CI_Low": sp_l, "CI_High": sp_h, "p_raw": np.nan},
]
pdf = pd.DataFrame(paired_rows)
valid_idx = pdf["p_raw"].notna().values
order = np.argsort(pdf.loc[valid_idx, "p_raw"].values)
m_v = int(np.sum(valid_idx))
p_holm_arr = np.full(len(pdf), np.nan)
run_max = 0.0
v_indices = np.where(valid_idx)[0]
for rank, pos in enumerate(order):
    adj = min(1.0, float(pdf["p_raw"].iloc[v_indices[pos]]) * (m_v - rank))
    run_max = max(run_max, adj)
    p_holm_arr[v_indices[pos]] = run_max
pdf["p_holm"] = p_holm_arr
pdf.to_csv(rep_dir / "v3_paired_bootstrap_holm.csv", index=False)
print("V3 audit CSVs generated.")
