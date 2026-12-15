from pathlib import Path
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(42)

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def winkler_vec(yt, lo, hi, a=0.05):
    return (hi - lo) + (2.0 / a) * np.maximum(lo - yt, 0.0) + (2.0 / a) * np.maximum(yt - hi, 0.0)

def block_boot_ci_city_stratified(df_eval, stat_fn, block_len=14, B=1000):
    """按城市分层 14 天不重叠块自助法，返回 (obs, ci_lo, ci_hi)"""
    obs = stat_fn(df_eval)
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
        sub = df_eval.iloc[np.concatenate(sel)]
        vals[b] = stat_fn(sub)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(obs), float(lo), float(hi)

def block_boot_single_city(df_city, stat_fn, block_len=14, B=1000):
    obs = stat_fn(df_city)
    n = len(df_city)
    blocks = [np.arange(i, min(i + block_len, n)) for i in range(0, n, block_len)]
    n_b = len(blocks)
    vals = np.empty(B, dtype=float)
    for b in range(B):
        pick = rng.integers(0, n_b, size=n_b)
        idx = np.concatenate([blocks[k] for k in pick])
        vals[b] = stat_fn(df_city.iloc[idx])
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(obs), float(lo), float(hi)

print("=== [V2.1 Audit 1] 核查 U3 Conformal 在 35 天标签成熟期 (7d目标 + 28d报迟) 下的实时可用性 ===")
u_int = pd.read_parquet(proc_dir / "v2_u0_u4_intervals.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
q95_init = float(np.median((u_int["u0_hi"] - u_int["y_hat_pois"]) / np.sqrt(np.maximum(u_int["y_hat_pois"], 10.0))))
s_te = np.abs(u_int["target_7d_sum"].values - u_int["y_hat_pois"].values) / np.sqrt(np.maximum(u_int["y_hat_pois"].values, 10.0))

for embargo_d, tag in [(7, "u3_emb7"), (35, "u3_emb35")]:
    lo_arr = np.zeros(len(u_int))
    hi_arr = np.zeros(len(u_int))
    for _, idx in u_int.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        buf = [q95_init] * 90
        for pos, i in enumerate(idx):
            if pos >= embargo_d:
                buf.append(float(s_te[idx[pos - embargo_d]]))
            ql = float(np.quantile(buf[-90:], 0.95))
            rad = ql * np.sqrt(max(u_int["y_hat_pois"].iloc[i], 10.0))
            lo_arr[i] = max(u_int["y_hat_pois"].iloc[i] - rad, 0.0)
            hi_arr[i] = u_int["y_hat_pois"].iloc[i] + rad
    u_int[f"{tag}_lo"] = lo_arr
    u_int[f"{tag}_hi"] = hi_arr

    yt = u_int["target_7d_sum"].values
    cov_all = np.mean((yt >= lo_arr) & (yt <= hi_arr)) * 100.0
    m_pk = u_int["phase"].values == "peak"
    cov_pk = np.mean((yt[m_pk] >= lo_arr[m_pk]) & (yt[m_pk] <= hi_arr[m_pk])) * 100.0
    w_mean = np.mean(hi_arr - lo_arr)
    w_med  = np.median(hi_arr - lo_arr)
    wink   = np.mean(winkler_vec(yt, lo_arr, hi_arr))
    print(f"  U3 (Embargo={embargo_d:2d}d) | All_Cov={cov_all:.2f}% | Peak_Cov={cov_pk:.2f}% | MeanW={w_mean:.2f} | MedW={w_med:.2f} | Winkler_95={wink:.2f}")

# U3 vs U0 的 Peak 覆盖率 95% CI 与 Winkler_95 差值 95% CI
u_int["w_u0"]   = winkler_vec(u_int["target_7d_sum"].values, u_int["u0_lo"].values, u_int["u0_hi"].values)
u_int["w_u3_7"] = winkler_vec(u_int["target_7d_sum"].values, u_int["u3_emb7_lo"].values, u_int["u3_emb7_hi"].values)
u_int["w_u3_35"] = winkler_vec(u_int["target_7d_sum"].values, u_int["u3_emb35_lo"].values, u_int["u3_emb35_hi"].values)

pk_df = u_int[u_int["phase"] == "peak"].reset_index(drop=True)
pk_u0_obs, pk_u0_lo, pk_u0_hi = block_boot_ci_city_stratified(
    pk_df, lambda d: np.mean((d["target_7d_sum"] >= d["u0_lo"]) & (d["target_7d_sum"] <= d["u0_hi"])) * 100.0
)
pk_u3_obs, pk_u3_lo, pk_u3_hi = block_boot_ci_city_stratified(
    pk_df, lambda d: np.mean((d["target_7d_sum"] >= d["u3_emb7_lo"]) & (d["target_7d_sum"] <= d["u3_emb7_hi"])) * 100.0
)
pk_u35_obs, pk_u35_lo, pk_u35_hi = block_boot_ci_city_stratified(
    pk_df, lambda d: np.mean((d["target_7d_sum"] >= d["u3_emb35_lo"]) & (d["target_7d_sum"] <= d["u3_emb35_hi"])) * 100.0
)
wk_diff_obs, wk_diff_lo, wk_diff_hi = block_boot_ci_city_stratified(
    u_int, lambda d: float(np.mean(d["w_u3_7"] - d["w_u0"]))
)
wk35_diff_obs, wk35_diff_lo, wk35_diff_hi = block_boot_ci_city_stratified(
    u_int, lambda d: float(np.mean(d["w_u3_35"] - d["w_u0"]))
)

print("\n=== [V2.1 Audit 2] 不确定性核心指标 95% Block Bootstrap 置信区间 ===")
print(f"  U0 Peak Coverage:          {pk_u0_obs:.2f}% (95% CI: {pk_u0_lo:.2f}% to {pk_u0_hi:.2f}%)")
print(f"  U3 (7d) Peak Coverage:     {pk_u3_obs:.2f}% (95% CI: {pk_u3_lo:.2f}% to {pk_u3_hi:.2f}%)")
print(f"  U3 (35d) Peak Coverage:    {pk_u35_obs:.2f}% (95% CI: {pk_u35_lo:.2f}% to {pk_u35_hi:.2f}%)")
print(f"  Winkler_95 Diff (U3_7 - U0):  {wk_diff_obs:+.2f} (95% CI: {wk_diff_lo:+.2f} to {wk_diff_hi:+.2f})")
print(f"  Winkler_95 Diff (U3_35 - U0): {wk35_diff_obs:+.2f} (95% CI: {wk35_diff_lo:+.2f} to {wk35_diff_hi:+.2f})")

print("\n=== [V2.1 Audit 3] 8 折 LOCO-CV 逐城市及汇总 95% Block Bootstrap 置信区间 ===")
loco_p = pd.read_parquet(proc_dir / "v2_loco_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)

loco_ci_rows = []
for muni6, g in loco_p.groupby("muni6", sort=True):
    g = g.reset_index(drop=True)
    cname = g["city"].iloc[0]
    zs_o, zs_l, zs_h = block_boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values))
    in_o, in_l, in_h = block_boot_single_city(g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_indomain"].values))
    df_o, df_l, df_h = block_boot_single_city(
        g, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values) - wape_fn(d["target_7d_sum"].values, d["pred_indomain"].values)
    )
    loco_ci_rows.append({
        "City": cname,
        "InDomain_WAPE": f"{in_o:.2f}% ({in_l:.2f}–{in_h:.2f})",
        "ZeroShot_WAPE": f"{zs_o:.2f}% ({zs_l:.2f}–{zs_h:.2f})",
        "Diff_ZS_minus_InDomain": f"{df_o:+.2f}% ({df_l:+.2f} to {df_h:+.2f})",
    })

# 汇总 Micro-WAPE 与 Macro-WAPE 95% CI
micro_zs_o, micro_zs_l, micro_zs_h = block_boot_ci_city_stratified(
    loco_p, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_loco_zs"].values)
)
macro_zs_o, macro_zs_l, macro_zs_h = block_boot_ci_city_stratified(
    loco_p, lambda d: float(d.groupby("muni6").apply(lambda x: wape_fn(x["target_7d_sum"].values, x["pred_loco_zs"].values)).mean())
)
micro_in_o, micro_in_l, micro_in_h = block_boot_ci_city_stratified(
    loco_p, lambda d: wape_fn(d["target_7d_sum"].values, d["pred_indomain"].values)
)

loco_ci_df = pd.DataFrame(loco_ci_rows)
loco_ci_df.to_csv(rep_dir / "v2_1_loco_ci_audit.csv", index=False)
print(loco_ci_df.to_string(index=False))
print(f"\n  Pooled In-Domain Micro-WAPE: {micro_in_o:.2f}% (95% CI: {micro_in_l:.2f}% to {micro_in_h:.2f}%)")
print(f"  Pooled Zero-Shot Micro-WAPE: {micro_zs_o:.2f}% (95% CI: {micro_zs_l:.2f}% to {micro_zs_h:.2f}%)")
print(f"  Pooled Zero-Shot Macro-WAPE: {macro_zs_o:.2f}% (95% CI: {macro_zs_l:.2f}% to {macro_zs_h:.2f}%)")

print("\n=== [V2.1 Audit 4] M0–M4 总体 Micro-WAPE 95% Block Bootstrap 置信区间 ===")
m_p = pd.read_parquet(proc_dir / "v2_m0_m4_predictions.parquet").sort_values(["muni6", "date"]).reset_index(drop=True)
for col, lbl in [
    ("pred_M0_Ideal_Settled", "M0_Ideal"),
    ("pred_M1_Naive_Deployment", "M1_Naive"),
    ("pred_M2_DelayAware_XGB", "M2_DelayAware"),
    ("pred_M3_BayesNowcast_SettledXGB", "M3_Nowcast"),
    ("pred_M4_BayesNowcast_DelayAwareXGB", "M4_Combo"),
]:
    mo, ml, mh = block_boot_ci_city_stratified(m_p, lambda d, c=col: wape_fn(d["target_7d_sum"].values, d[c].values))
    print(f"  {lbl:<14}: {mo:.2f}% (95% CI: {ml:.2f}% to {mh:.2f}%)")

print("\nV2.1 方法学与统计审计完成！")
