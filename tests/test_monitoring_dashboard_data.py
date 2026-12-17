"""Tests for the data logic of the monitoring dashboard."""

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from umcu_ai_apps.llm_monitoring.dashboard import data
from umcu_ai_apps.llm_monitoring.dashboard.data import (
    compare_latest_run,
    deviation_bands,
    filter_results,
    find_deviations,
    load_results,
    metric_help,
    y_axis_domain,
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


def test_deviation_bands_boundaries() -> None:
    bands = deviation_bands(average=0.5, y_min=0.4, y_max=0.6)
    assert bands["zone"].tolist() == [
        "Meer dan 10%",
        "5-10%",
        "Binnen 5%",
        "5-10%",
        "Meer dan 10%",
    ]
    assert bands["y_start"].tolist() == pytest.approx([0.4, 0.45, 0.475, 0.525, 0.55])
    assert bands["y_end"].tolist() == pytest.approx([0.45, 0.475, 0.525, 0.55, 0.6])


def test_deviation_bands_are_clipped_to_the_axis() -> None:
    # 0.98 * 1.05 is above the axis maximum, so the upper yellow and red bands
    # fall away and the green band is cut off.
    bands = deviation_bands(average=0.98, y_min=0.0, y_max=1.0)
    assert bands["zone"].tolist() == ["Meer dan 10%", "5-10%", "Binnen 5%"]
    assert bands["y_end"].iloc[-1] == pytest.approx(1.0)


@pytest.mark.parametrize("average", [0.0, float("nan")])
def test_deviation_bands_without_usable_average(average: float) -> None:
    assert deviation_bands(average, y_min=0.0, y_max=1.0).empty


def test_y_axis_domain_zooms_in_on_bands_and_outliers() -> None:
    # The 10% band limits (45-55) span more than the data, then an outlier at 70
    # stretches the top; 10% of the span is added as padding.
    assert y_axis_domain(pd.Series([49.0, 51.0]), 50.0, 100.0) == pytest.approx(
        (44.0, 56.0)
    )
    assert y_axis_domain(pd.Series([50.0, 70.0]), 50.0, 100.0) == pytest.approx(
        (42.5, 72.5)
    )


def test_y_axis_domain_stays_within_metric_limits() -> None:
    assert y_axis_domain(pd.Series([0.0, 1.0]), 0.5, 1.0) == pytest.approx((0.0, 1.0))
    assert y_axis_domain(pd.Series([0.0]), 0.0, 1.0) == pytest.approx((0.0, 0.1))
    assert y_axis_domain(pd.Series([], dtype=float), float("nan"), 1.0) == (0.0, 1.0)


def test_metric_help_explains_metric_and_change() -> None:
    assert "Flesch-Douma" in metric_help("readability")
    assert "twee weken" in metric_help("readability")
    assert metric_help("unknown_metric").startswith("Het percentage")


def test_filter_results_adds_std_over_patients() -> None:
    results = make_results([0.4, 0.6], days=[0, 0]).assign(
        monitoring_run_id=1, model="gpt-4o"
    )
    runs = filter_results(results, "ontslagbrieven")
    assert runs["value"].tolist() == [pytest.approx(0.5)]
    assert runs["std"].tolist() == [pytest.approx(0.1414, abs=1e-4)]
