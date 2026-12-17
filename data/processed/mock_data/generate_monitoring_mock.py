"""Generate mock monitoring data that mirrors the monitoring database tables.

Writes ``monitoring_run.csv`` and ``metric_result.csv`` next to this script, so the
monitoring dashboard can be tested before real metrics exist.
"""

from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

OUT_DIR = Path(__file__).parent
PROJECT = "ontslagbrieven"
START_DATE = date(2026, 10, 1)
END_DATE = date(2026, 12, 17)
# The project switched models on this date; runs before it use the old model.
SWITCH_DATE = date(2026, 12, 1)
OLD_MODEL, NEW_MODEL = "gpt-4o", "gpt-4.1-mini"
RUN_TIME = time(2, 0)
DEPARTMENTS = ["ORT", "CAR", "NEU"]
PATIENTS_PER_RUN = 10
# Encounter-style ids; a separate range from the 2000001+ ids in evaluation_data.
FIRST_REFERENCE_ID = 3000001
# (mean, std, min, max) per metric; readability is a Flesch-Douma score, the rest 0-1.
METRICS = {
    "compression": (0.45, 0.05, 0.0, 1.0),
    "coverage": (0.80, 0.05, 0.0, 1.0),
    "readability": (55.0, 6.0, 0.0, 100.0),
    "bleu_unigram": (0.40, 0.05, 0.0, 1.0),
}
# Offset and drift in units of the metric's std, so the model switch shows up as a
# visible step followed by a slow decline on the dashboard.
NEW_MODEL_STEP = -1.0
NEW_MODEL_DRIFT = -1.0


def main() -> None:
    """Generate one run per day with all metrics per patient and write both tables."""
    rng = np.random.default_rng(42)
    n_days = (END_DATE - START_DATE).days + 1
    n_new_model_days = (END_DATE - SWITCH_DATE).days + 1
    runs, results = [], []
    for day in range(n_days):
        run_date = START_DATE + timedelta(days=day)
        model = NEW_MODEL if run_date >= SWITCH_DATE else OLD_MODEL
        days_on_new_model = (run_date - SWITCH_DATE).days
        run_id = len(runs) + 1
        runs.append(
            {
                "id": run_id,
                "project": PROJECT,
                "model": model,
                "mlflow_run_id": rng.bytes(16).hex(),
                "created_at": datetime.combine(run_date, RUN_TIME),
            }
        )
        # Every run evaluates new discharge letters, so each patient appears once.
        for _ in range(PATIENTS_PER_RUN):
            reference_id = str(FIRST_REFERENCE_ID + len(results) // len(METRICS))
            department = str(rng.choice(DEPARTMENTS))
            for name, (mean, std, low, high) in METRICS.items():
                shift = 0.0
                if model == NEW_MODEL:
                    progress = days_on_new_model / max(n_new_model_days - 1, 1)
                    shift = std * (NEW_MODEL_STEP + NEW_MODEL_DRIFT * progress)
                value = np.clip(rng.normal(mean + shift, std), low, high)
                results.append(
                    {
                        "id": len(results) + 1,
                        "monitoring_run_id": run_id,
                        "reference_id": reference_id,
                        "metric_name": name,
                        "metric_type": "simple",
                        "value": round(float(value), 4),
                        "department": department,
                    }
                )
    runs_df, results_df = pd.DataFrame(runs), pd.DataFrame(results)
    assert results_df["monitoring_run_id"].isin(runs_df["id"]).all()
    runs_df.to_csv(OUT_DIR / "monitoring_run.csv", index=False)
    results_df.to_csv(OUT_DIR / "metric_result.csv", index=False)


if __name__ == "__main__":
    main()
