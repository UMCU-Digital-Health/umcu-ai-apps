"""Tests for the data logic of the monitoring dashboard."""

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from umcu_ai_apps.llm_monitoring.dashboard import data
from umcu_ai_apps.llm_monitoring.dashboard.data import (
    compare_latest_run,
    filter_results,
    find_deviations,
    load_results,
)
from umcu_ai_apps.llm_monitoring.database.models import (
    Base,
    MetricResultRecord,
    MonitoringRun,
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
        load_results("PROD")


@pytest.fixture
def acc_database(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[sessionmaker, list[str]]:
    """Replace the ACC database with an in-memory SQLite database.

    Returns the session factory and the environments the dashboard asked for.
    """
    # SQLite has no schemas, so the llm_monitoring schema is mapped away.
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"llm_monitoring": None}},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    requested: list[str] = []

    def fake_session_factory(db_env: str) -> sessionmaker:
        requested.append(db_env)
        return factory

    monkeypatch.setattr(data, "get_session_factory", fake_session_factory)
    return factory, requested


def test_load_results_acc_matches_mock_columns(
    acc_database: tuple[sessionmaker, list[str]],
) -> None:
    session_factory, requested = acc_database
    with session_factory() as session:
        run = MonitoringRun(project="ontslagbrieven", model="gpt-4o")
        run.metric_results_relation.append(
            MetricResultRecord(
                metric_name="coverage",
                metric_type="simple",
                value=0.8,
                department="ORT",
            )
        )
        session.add(run)
        session.commit()

    results = load_results("ACC")

    assert requested == ["ACC"]
    assert list(results.columns) == list(load_results("MOCK").columns)
    assert pd.api.types.is_datetime64_any_dtype(results["created_at"])
    # The run has no MLflow id, which must not drop it from the dashboard.
    assert filter_results(results, "ontslagbrieven")["value"].tolist() == [0.8]


def test_load_results_acc_empty_database(
    acc_database: tuple[sessionmaker, list[str]],
) -> None:
    results = load_results("ACC")
    assert results.empty
    assert pd.api.types.is_datetime64_any_dtype(results["created_at"])
