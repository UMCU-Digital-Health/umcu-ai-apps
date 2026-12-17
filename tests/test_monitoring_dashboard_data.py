"""Tests for the data logic of the monitoring dashboard."""

import pandas as pd
import pytest

from umcu_ai_apps.llm_monitoring.dashboard.data import (
    MODEL,
    compare_latest_run,
    filter_results,
    find_deviations,
    load_results,
)


def make_results(values: list[float], days: list[int]) -> pd.DataFrame:
    """Build results for one metric, one value per run on the given day offsets."""
    start = pd.Timestamp("2026-01-01")
    return pd.DataFrame(
        {
            "monitoring_run_id": range(len(values)),
            "metric_name": "coverage",
            "metric_type": "simple",
            "value": values,
            "department": "ORT",
            "project": "ontslagbrieven",
            "model": MODEL,
            "mlflow_run_id": "abc",
            "created_at": [start + pd.Timedelta(days=d) for d in days],
        }
    )


def test_compare_latest_run_uses_two_week_window() -> None:
    # The run on day 0 falls outside the window of the run on day 21.
    results = make_results([0.1, 0.8, 0.6, 0.77], days=[0, 7, 14, 21])
    comparison = compare_latest_run(filter_results(results, "ontslagbrieven"))
    row = comparison.iloc[0]
    assert row["value"] == pytest.approx(0.77)
    assert row["baseline"] == pytest.approx(0.7)
    assert row["pct_change"] == pytest.approx(10.0)


def test_compare_latest_run_without_history_has_no_change() -> None:
    comparison = compare_latest_run(make_results([0.5], days=[0]))
    assert comparison["pct_change"].isna().all()


def test_find_deviations_threshold() -> None:
    small = make_results([0.8, 0.82], days=[0, 7])
    large = make_results([0.8, 0.9], days=[0, 7])
    assert find_deviations(small).empty
    assert len(find_deviations(large)) == 1


def test_filter_results_averages_departments_and_skips_other_models() -> None:
    results = pd.concat(
        [
            make_results([0.4], days=[0]),
            make_results([0.6], days=[0]).assign(department="CAR"),
            make_results([0.0], days=[0]).assign(model="other"),
        ]
    )
    assert filter_results(results, "ontslagbrieven")["value"].tolist() == [0.5]
    assert filter_results(results, "ontslagbrieven", "CAR")["value"].tolist() == [0.6]


def test_load_results_mock_and_unavailable_environment() -> None:
    assert not load_results("MOCK").empty
    with pytest.raises(NotImplementedError):
        load_results("ACC")
