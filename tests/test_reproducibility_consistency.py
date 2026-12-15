from pathlib import Path
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
def wape(y, yh): return float((y - yh).abs().sum() / y.sum())

def test_all():
    flow = pd.read_csv(REPO / "results/metrics/cohort_flow.csv").set_index("step")
    assert int(flow.loc["1_raw_sinan_extract", "records"]) == 3608654
    assert int(flow.loc["5b_episode_deduplication", "records"]) == 2965270
    assert int(flow.loc["5b_episode_deduplication", "period_2010_2023"]) + int(flow.loc["5b_episode_deduplication", "period_2024_2025"]) == 2965270

    d22 = pd.read_csv(REPO / "results/predictions/predictions_2022_2023_notification.csv", dtype={"city_id": str})
    assert len(d22) == 5784 and d22["city_id"].nunique() == 8
    orig = pd.to_datetime(d22["forecast_origin"])
    assert (pd.to_datetime(d22["target_start"]) == orig + pd.Timedelta(days=1)).all()
    assert (pd.to_datetime(d22["target_end"]) == orig + pd.Timedelta(days=7)).all()
    assert abs(wape(d22["y_true"], d22["pred_M0_Ideal_Settled"]) - 0.1424) < 0.001
    assert abs(wape(d22["y_true"], d22["pred_M1_Naive_Deployment"]) - 0.6772) < 0.001
    assert abs(wape(d22["y_true"], d22["pred_M2_DelayAware_XGB"]) - 0.2414) < 0.001

    d24 = pd.read_csv(REPO / "results/predictions/predictions_2024_2025_notification.csv", dtype={"city_id": str})
    assert len(d24) == 5792 and ((d24["y_true"] > d24["outbreak_threshold"]).astype(int) == d24["outbreak_label"]).all()
    assert abs(wape(d24["y_true"], d24["pred_NBGLM_lin"]) - 0.2423) < 0.001
    assert abs(wape(d24["y_true"], d24["pred_B1"]) - 0.2487) < 0.001
    assert abs(wape(d24["y_true"], d24["pred_M2_21"]) - 0.2724) < 0.002

    waves = pd.read_csv(REPO / "results/metrics/frozen_per_wave_ew_2024_2025.csv", dtype={"City": str})
    assert len(waves) == 8 and (waves["Type"] == "Left-censored").sum() == 4
    inc = waves[waves["Type"] == "Incident"]
    assert len(inc) == 4 and int((inc["Lead_Days"] > 0).sum()) == 2 and abs(float(inc["Lead_Days"].median()) - 4.0) < 1e-6

    bad_ext = {".dbc", ".dbf", ".nc", ".grib", ".docx", ".zip"}
    bad_col = {"NU_IDADE_N", "CS_SEXO", "ID_MUNICIP", "CPF", "NOME"}
    for p in REPO.rglob("*"):
        if ".git" in p.parts or not p.is_file(): continue
        assert p.suffix.lower() not in bad_ext, f"Forbidden: {p}"
        if p.suffix.lower() == ".csv":
            cols = set(pd.read_csv(p, nrows=1).columns)
            assert not (cols & bad_col), f"PII col in {p}: {cols & bad_col}"
    print("[PASS] 全部真数据指标重算、8波预警合并、时间边界与隐私隔离测试均通过！")

if __name__ == "__main__": test_all()
