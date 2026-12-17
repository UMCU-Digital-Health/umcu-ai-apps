"""Generate mock monitoring data that mirrors the monitoring database tables.

Writes ``monitoring_run.csv`` and ``metric_result.csv`` next to this script, so the
monitoring dashboard can be tested before real metrics exist.
"""

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

OUT_DIR = Path(__file__).parent
PROJECT = "ontslagbrieven"
MODELS = ["gpt-4o", "gpt-4.1-mini"]
DEPARTMENTS = ["ORT", "CAR", "NEU"]
# (mean, std, min, max) per metric; readability is a Flesch-Douma score, the rest 0-1.
METRICS = {
    "compression": (0.45, 0.05, 0.0, 1.0),
    "coverage": (0.80, 0.05, 0.0, 1.0),
    "readability": (55.0, 6.0, 0.0, 100.0),
    "bleu_unigram": (0.40, 0.05, 0.0, 1.0),
}
N_WEEKS = 26


def main() -> None:
    """Generate weekly runs per model and write both tables as CSV."""
    rng = np.random.default_rng(42)
    start = datetime(2026, 12, 14, 2, 0) - timedelta(weeks=N_WEEKS - 1)
    runs, results = [], []
    for week in range(N_WEEKS):
        for model in MODELS:
            run_id = len(runs) + 1
            runs.append(
                {
                    "id": run_id,
                    "project": PROJECT,
                    "model": model,
                    "mlflow_run_id": rng.bytes(16).hex(),
                    "created_at": start + timedelta(weeks=week),
                }
            )
            for department in DEPARTMENTS:
                for name, (mean, std, low, high) in METRICS.items():
                    # Downward drift for the mini model gives the dashboard a trend.
                    drift = -std * week / N_WEEKS if model == "gpt-4.1-mini" else 0
                    value = np.clip(rng.normal(mean + drift, std), low, high)
                    results.append(
                        {
                            "id": len(results) + 1,
                            "monitoring_run_id": run_id,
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
