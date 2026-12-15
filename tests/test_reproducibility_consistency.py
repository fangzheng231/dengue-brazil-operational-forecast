import subprocess
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
def wape(y, yh): return float((y - yh).abs().sum() / y.sum())

def test_all():
    flow = pd.read_csv(REPO / "results/metrics/cohort_flow.csv").set_index("step")
    assert int(flow.loc["1_eight_city_raw_extract", "records"]) == 3608654
    assert int(flow.loc["5_valid_nonnegative_notif_lag", "records"]) == 2965270
    assert int(flow.loc["5_valid_nonnegative_notif_lag", "period_2010_2023"]) + int(flow.loc["5_valid_nonnegative_notif_lag", "period_2024_2025"]) == 2965270

    d22 = pd.read_csv(REPO / "results/predictions/predictions_2022_2023_notification.csv", dtype={"city_id": str})
    assert len(d22) == 5784 and not d22.duplicated(["city_id", "forecast_origin"]).any()
    orig = pd.to_datetime(d22["forecast_origin"])
    assert (pd.to_datetime(d22["target_start"]) == orig + pd.Timedelta(days=1)).all()
    assert (pd.to_datetime(d22["target_end"]) == orig + pd.Timedelta(days=7)).all()
    assert abs(wape(d22["y_true"], d22["pred_M0_Ideal_Settled"]) - 0.1424) < 0.001
    assert abs(wape(d22["y_true"], d22["pred_M1_Naive_Deployment"]) - 0.6772) < 0.001
    assert abs(wape(d22["y_true"], d22["pred_M2_DelayAware_XGB"]) - 0.2414) < 0.001

    d24 = pd.read_csv(REPO / "results/predictions/predictions_2024_2025_notification.csv", dtype={"city_id": str})
    assert len(d24) == 5792 and not d24.duplicated(["city_id", "forecast_origin"]).any()
    assert ((d24["y_true"] > d24["outbreak_threshold"]).astype(int) == d24["outbreak_label"]).all()
    assert abs(wape(d24["y_true"], d24["pred_NBGLM_lin"]) - 0.2423) < 0.001
    assert abs(wape(d24["y_true"], d24["pred_B1"]) - 0.2487) < 0.001
    assert abs(wape(d24["y_true"], d24["pred_M2_21"]) - 0.2724) < 0.002

    for fn in ["predictions_visible_u7_2022_2023.csv", "predictions_visible_u7_2024_2025.csv"]:
        u = pd.read_csv(REPO / "results/predictions" / fn, dtype={"city_id": str})
        assert not u.duplicated(["city_id", "forecast_origin"]).any()
        cov = ((u["y_true"] >= u["u7_lo"]) & (u["y_true"] <= u["u7_hi"])).astype(int)
        assert (cov == u["covered_95"]).all() and cov.mean() > 0.85
        wk = (u["u7_hi"] - u["u7_lo"]) + 40.0 * np.maximum(u["u7_lo"] - u["y_true"], 0) + 40.0 * np.maximum(u["y_true"] - u["u7_hi"], 0)
        assert np.allclose(wk, u["winkler_95"], atol=0.05)

    dig = pd.read_csv(REPO / "results/predictions/predictions_2024_2025_digitization.csv", dtype={"city_id": str})
    assert len(dig) == 5792 and not dig.duplicated(["city_id", "forecast_origin"]).any()
    assert dig["digita_rt_7d_sum"].sum() <= dig["rt_7d_sum"].sum()

    waves = pd.read_csv(REPO / "results/metrics/frozen_per_wave_ew_2024_2025.csv", dtype={"City": str})
    assert len(waves) == 8 and (waves["Type"] == "Left-censored").sum() == 4
    inc = waves[waves["Type"] == "Incident"]
    assert len(inc) == 4 and int((inc["Lead_Days"] > 0).sum()) == 2 and abs(float(inc["Lead_Days"].median()) - 4.0) < 1e-6

    mp = pd.read_csv(REPO / "docs/TABLE_FIGURE_MAPPING.csv")
    for s in mp["script"]: assert (REPO / "scripts" / s).exists() or (REPO / s).exists(), f"Missing script: {s}"

    tracked = subprocess.check_output(["git", "-C", str(REPO), "ls-files"], text=True).splitlines()
    bad_ext = {".dbc", ".dbf", ".nc", ".grib", ".docx", ".zip"}
    bad_col = {"NU_IDADE_N", "CS_SEXO", "ID_MUNICIP", "CPF", "NOME"}
    for rel in tracked:
        p = REPO / rel
        if not p.is_file(): continue
        assert p.suffix.lower() not in bad_ext, f"Forbidden tracked file: {rel}"
        if p.suffix.lower() == ".csv":
            cols = set(pd.read_csv(p, nrows=1).columns)
            assert not (cols & bad_col), f"PII column in {rel}: {cols & bad_col}"
    print("[PASS] 全部真数据指标、Visible-U7区间与Winkler、DT_DIGITA审计、23项脚本映射及Git追踪隐私检查均通过！")

if __name__ == "__main__": test_all()
