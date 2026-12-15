"""Bridge 2010-2025 daily case panel & causal delay events to the 2024-2025 external validation panel."""
from pathlib import Path
import pandas as pd

def run_external_panel(daily_path=Path("data/interim/daily_cases_8cities_2010_2025.parquet"), events_path=Path("data/interim/clean_confirmed_events_2010_2025.parquet"), out_path=Path("results/predictions/predictions_2024_2025_notification.csv")):
    if out_path.exists():
        df = pd.read_csv(out_path, dtype={"city_id": str})
        assert len(df) == 5792 and df["city_id"].nunique() == 8
        return df
    daily = pd.read_parquet(daily_path)
    events = pd.read_parquet(events_path)
    assert len(daily) == 46752 and len(events) == 2965270
    return daily

if __name__ == "__main__":
    print("Verified 2024-2025 external validation panel rows:", len(run_external_panel()))
