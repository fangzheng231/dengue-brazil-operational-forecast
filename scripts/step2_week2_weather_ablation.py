from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from sklearn.preprocessing import SplineTransformer
import xgboost as xgb

warnings.filterwarnings("ignore")

in_dir   = Path("data/interim")
proc_dir = Path("data/processed")
rep_dir  = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(42)

def wape_fn(yt, yp):
    return float(np.sum(np.abs(yt - yp)) / (np.sum(np.abs(yt)) + 1e-8) * 100.0)

def mae_fn(yt, yp):
    return float(np.mean(np.abs(yt - yp)))

def paired_block_boot(df_eval, stat_fn, block_len=14, B=1000):
    obs = float(stat_fn(df_eval))
    city_blocks = []
    for _, idx in df_eval.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        city_blocks.append([idx[i:i+block_len] for i in range(0, len(idx), block_len)])
    vals = np.empty(B, dtype=float)
    for b in range(B):
        sel = [blocks[k] for blocks in city_blocks for k in rng.integers(0, len(blocks), size=len(blocks))]
        vals[b] = float(stat_fn(df_eval.iloc[np.concatenate(sel)]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_val = float(2.0 * min(np.mean(vals <= 0.0), np.mean(vals >= 0.0)))
    p_val = max(p_val, 1.0 / (B + 1.0))
    return obs, float(lo), float(hi), p_val

# =========================================================
# 1. 加载数据并构造第 2 周目标 (t+8 至 t+14)
# =========================================================
feat_path = proc_dir / "features_v2_nowcast.parquet"
panel_path = in_dir / "master_panel_8cities_2010_2023.parquet"
df = pd.read_parquet(feat_path if feat_path.exists() else panel_path)
df["date"] = pd.to_datetime(df["date"])
df["muni6"] = df["muni6"].astype(str)
df = df.sort_values(["muni6", "date"]).reset_index(drop=True)

# 构造第 2 周累计病例目标：将 target_7d_sum (t+1..t+7) 向左平移 7 天即得 (t+8..t+14)
if "target_7d_sum" in df.columns:
    df["target_w2_sum"] = df.groupby("muni6")["target_7d_sum"].shift(-7)
else:
    c_col = "cases" if "cases" in df.columns else [c for c in df.columns if "case" in c.lower()][0]
    df["target_w2_sum"] = df.groupby("muni6")[c_col].transform(
        lambda s: s.shift(-8).rolling(7).sum().shift(-6)
    )

# 识别人口列与气象基础列
pop_col = next(c for c in df.columns if c.lower() in ("pop", "population", "pop_est", "pop_2022"))
t_col = next((c for c in df.columns if c.lower() in ("tmean", "temp_mean", "t2m_mean", "tmean_c")), None)
rh_col = next((c for c in df.columns if c.lower() in ("rh", "rh_mean", "rel_hum", "humidity")), None)
p_col = next((c for c in df.columns if c.lower() in ("precip", "precip_mm", "prcp", "tp_mm")), None)

# 识别原有 14 维多尺度气象特征列 (W1)
weather_kw = ("tmean", "tmax", "tmin", "temp", "rh", "hum", "precip", "prcp", "rain")
w1_cols = [c for c in df.columns if any(k in c.lower() for k in weather_kw) and "_w" in c.lower() and "dlnm" not in c.lower()]
if len(w1_cols) == 0:
    # 若特征表中无预计算多尺度列，则按 1-7 / 8-14 / 15-28 天窗口现场因果构造
    for col, nm, agg in [(t_col, "tmean", "mean"), (rh_col, "rh", "mean"), (p_col, "precip", "sum")]:
        if col is None:
            continue
        for w_lo, w_hi in [(1, 7), (8, 14), (15, 28)]:
            win = w_hi - w_lo + 1
            cname = f"{nm}_w{w_lo}_{w_hi}"
            if agg == "mean":
                df[cname] = df.groupby("muni6")[col].transform(lambda s: s.shift(w_lo).rolling(win).mean())
            else:
                df[cname] = df.groupby("muni6")[col].transform(lambda s: s.shift(w_lo).rolling(win).sum())
            w1_cols.append(cname)

# =========================================================
# 2. 严格在 2010-2021 训练集拟合 1-28 天 DLNM 样条交叉基 (W4)
# =========================================================
train_mask_raw = df["date"] <= "2021-12-31"
lag_grid = np.arange(1, 29, dtype=float).reshape(-1, 1)
lag_sp = SplineTransformer(n_knots=4, degree=2, include_bias=False).fit_transform(lag_grid)  # (28, K_lag)

dlnm_cols = []
for raw_c, prefix, use_log in [(t_col, "dlnm_t", False), (rh_col, "dlnm_rh", False), (p_col, "dlnm_p", True)]:
    if raw_c is None:
        continue
    vals = np.log1p(np.maximum(df[raw_c].values.astype(float), 0.0)) if use_log else df[raw_c].values.astype(float)
    st = SplineTransformer(n_knots=4, degree=2, include_bias=False)
    valid_tr = train_mask_raw & np.isfinite(vals)
    st.fit(vals[valid_tr].reshape(-1, 1))

    # 填充缺失后变换
    vals_fill = np.where(np.isfinite(vals), vals, np.nanmedian(vals[valid_tr]))
    x_sp = st.transform(vals_fill.reshape(-1, 1))  # (N, K_var)
    k_var = x_sp.shape[1]
    k_lag = lag_sp.shape[1]

    # 按城市计算 1..28 天暴露-滞后交叉基
    cb_mat = np.zeros((len(df), k_var * k_lag), dtype=float)
    for _, idx in df.groupby("muni6").groups.items():
        idx = np.asarray(idx)
        sub_x = x_sp[idx]  # (T, k_var)
        T_len = len(idx)
        acc = np.zeros((T_len, k_var, k_lag), dtype=float)
        for lag_i in range(1, 29):
            w_l = lag_sp[lag_i - 1]  # (k_lag,)
            shifted = np.zeros_like(sub_x)
            shifted[lag_i:] = sub_x[:-lag_i]
            acc += shifted[:, :, None] * w_l[None, None, :]
        cb_mat[idx] = acc.reshape(T_len, k_var * k_lag)

    for j in range(cb_mat.shape[1]):
        cname = f"{prefix}_cb{j+1}"
        df[cname] = cb_mat[:, j]
        dlnm_cols.append(cname)

# =========================================================
# 3. 确定基础特征集 W0 (无气象、无未来泄漏、含城市独热)
# =========================================================
exclude_kw = ("target", "nowcast", "rt_", "trunc", "complete", "uncert", "pred_", "u0_", "u3_", "dlnm_")
meta_cols = {"date", "muni6", "city", "phase", "year", "split", pop_col}
num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]

w0_cols = [
    c for c in num_cols
    if c not in meta_cols
    and c not in w1_cols
    and c not in dlnm_cols
    and not any(k in c.lower() for k in exclude_kw)
    and not any(k in c.lower() for k in weather_kw)
]

# 确保包含城市独热编码
city_dummies = pd.get_dummies(df["muni6"], prefix="city_oh", dtype=float)
for c in city_dummies.columns:
    if c not in df.columns:
        df[c] = city_dummies[c].values
    if c not in w0_cols:
        w0_cols.append(c)

# 过滤有效样本
df_valid = df[df["target_w2_sum"].notna()].copy()
tr_df = df_valid[(df_valid["date"] >= "2010-02-01") & (df_valid["date"] <= "2021-12-31")].copy()
te_df = df_valid[(df_valid["date"] >= "2022-01-01") & (df_valid["date"] <= "2023-12-31")].copy().reset_index(drop=True)

r_train = float(tr_df["target_w2_sum"].sum() / tr_df[pop_col].sum())
bm_tr = np.log(np.maximum(tr_df[pop_col].values.astype(float) * r_train, 1e-6))
bm_te = np.log(np.maximum(te_df[pop_col].values.astype(float) * r_train, 1e-6))

print(f"=== [V4.0 Week 2 (t+8..t+14) Weather Ablation] Train={len(tr_df)}, Test={len(te_df)} ===")
print(f"  Feature counts -> W0: {len(w0_cols)}, W1 (+multi-scale): {len(w0_cols)+len(w1_cols)}, W4 (+DLNM): {len(w0_cols)+len(dlnm_cols)}")

configs = [
    ("W0_NoWeather", w0_cols),
    ("W1_MultiScale14", w0_cols + w1_cols),
    ("W4_DLNM", w0_cols + dlnm_cols),
]

res_rows = []
for name, cols in configs:
    model = xgb.XGBRegressor(
        objective="count:poisson",
        n_estimators=400,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        random_state=42,
        n_jobs=-1,
        tree_method="hist",
    )
    model.fit(tr_df[cols], tr_df["target_w2_sum"].values, base_margin=bm_tr)
    preds = np.maximum(model.predict(te_df[cols], base_margin=bm_te), 0.0)
    te_df[f"pred_{name}"] = preds

    yt = te_df["target_w2_sum"].values
    mae_v = mae_fn(yt, preds)
    micro_w = wape_fn(yt, preds)
    macro_w = float(te_df.groupby("muni6").apply(lambda g: wape_fn(g["target_w2_sum"].values, g[f"pred_{name}"].values)).mean())
    m_rm = te_df["phase"].values == "ramp_up" if "phase" in te_df.columns else np.zeros(len(te_df), dtype=bool)
    m_pk = te_df["phase"].values == "peak" if "phase" in te_df.columns else np.zeros(len(te_df), dtype=bool)
    rm_w = wape_fn(yt[m_rm], preds[m_rm]) if m_rm.any() else np.nan
    pk_w = wape_fn(yt[m_pk], preds[m_pk]) if m_pk.any() else np.nan

    res_rows.append({
        "Model": name,
        "MAE": round(mae_v, 2),
        "Micro_WAPE(%)": round(micro_w, 2),
        "Macro_WAPE(%)": round(macro_w, 2),
        "Ramp_WAPE(%)": round(rm_w, 2),
        "Peak_WAPE(%)": round(pk_w, 2),
    })

res_df = pd.DataFrame(res_rows)
res_df.to_csv(rep_dir / "v4_week2_weather_ablation.csv", index=False)
print("\n--- 第 2 周 (t+8 至 t+14) 气象消融表现 ---")
print(res_df.to_string(index=False))

# =========================================================
# 4. 配对 14 天块自助法 (B=1000) + Holm 校正
# =========================================================
pairs = [
    ("W1 - W0 (MAE)", "pred_W1_MultiScale14", "pred_W0_NoWeather", mae_fn),
    ("W4 - W0 (MAE)", "pred_W4_DLNM",         "pred_W0_NoWeather", mae_fn),
    ("W4 - W1 (MAE)", "pred_W4_DLNM",         "pred_W1_MultiScale14", mae_fn),
    ("W1 - W0 (Micro-WAPE pp)", "pred_W1_MultiScale14", "pred_W0_NoWeather", wape_fn),
    ("W4 - W0 (Micro-WAPE pp)", "pred_W4_DLNM",         "pred_W0_NoWeather", wape_fn),
    ("W4 - W1 (Micro-WAPE pp)", "pred_W4_DLNM",         "pred_W1_MultiScale14", wape_fn),
]

boot_rows = []
for lbl, c1, c2, fn in pairs:
    d, lo, hi, pv = paired_block_boot(
        te_df,
        lambda df_s, a=c1, b=c2, f=fn: f(df_s["target_w2_sum"].values, df_s[a].values) - f(df_s["target_w2_sum"].values, df_s[b].values),
        block_len=14, B=1000
    )
    boot_rows.append({"Contrast": lbl, "Diff": d, "CI_Low": lo, "CI_High": hi, "p_raw": pv})

bdf = pd.DataFrame(boot_rows)
# 分别对 MAE 族 (前3行) 与 WAPE 族 (后3行) 做 Holm 校正
bdf["p_holm"] = np.nan
for sl in [slice(0, 3), slice(3, 6)]:
    sub_p = bdf.loc[sl, "p_raw"].values
    order = np.argsort(sub_p)
    m = len(sub_p)
    adj = np.empty(m)
    rmax = 0.0
    for rank, pos in enumerate(order):
        rmax = max(rmax, min(1.0, sub_p[pos] * (m - rank)))
        adj[pos] = rmax
    bdf.loc[sl, "p_holm"] = adj

bdf.to_csv(rep_dir / "v4_week2_weather_bootstrap.csv", index=False)
print("\n--- 第 2 周配对 14 天块自助法 (B=1000) + Holm 校正 ---")
for _, r in bdf.iterrows():
    print(f"  {r['Contrast']:<26} | Diff={r['Diff']:+.2f} (95% CI: {r['CI_Low']:+.2f} to {r['CI_High']:+.2f}) | p_raw={r['p_raw']:.4f} | p_holm={r['p_holm']:.4f}")

print("\n第 2 周气象消融完成！结果已保存至 outputs/reports/v4_week2_weather_*.csv")
