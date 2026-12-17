"""Loading and comparing monitoring results for the monitoring dashboard."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd
from sqlalchemy import select

from umcu_ai_apps.llm_monitoring.database.connection import get_session_factory
from umcu_ai_apps.llm_monitoring.database.models import (
    MetricResultRecord,
    MonitoringRun,
)

MOCK_DIR = Path(__file__).parents[4] / "data" / "processed" / "mock_data"
ENVIRONMENTS = ["MOCK", "ACC", "PROD"]
PROJECTS = [
    "ontslagbrieven",
    "shiftsync",
    "consultvoorbereiding",
    "patientbrieven",
]
# shortcut: only one model is monitored per project for now; make it a filter once
# projects compare models.
ALL_DEPARTMENTS = "Alle"
BASELINE_WINDOW = pd.Timedelta(weeks=2)
DEVIATION_THRESHOLD = 5.0
# Deviations from the period average (in %) up to which the chart background is
# green or yellow; beyond the last one it is red.
BAND_LIMITS = (DEVIATION_THRESHOLD, 10.0)
BAND_ZONES = ["Binnen 5%", "5-10%", "Meer dan 10%"]
BAND_COLORS = ["#2e7d32", "#f9a825", "#c62828"]
# Empty space above and below the data, as a fraction of the visible range.
AXIS_PADDING = 0.1


@dataclass(frozen=True)
class MetricConfig:
    """How a metric is displayed.

    Attributes
    ----------
    higher_is_better : bool
        Whether an increase is shown in green.
    max_value : float
        Highest possible value; the zoomed-in y-axis never goes beyond it.
    description : str
        Explanation of the metric for users, in Dutch.
    """

    higher_is_better: bool = True
    max_value: float = 1.0
    description: str = ""


METRIC_CONFIGS = {
    "compression": MetricConfig(
        higher_is_better=False,
        description=(
            "Compression: lengte van de gegenereerde brief ten opzichte van de "
            "referentiebrief. "
            "Een lagere waarde betekent een kortere brief; met dezelfde inhoud is "
            "korter beter."
        ),
    ),
    "coverage": MetricConfig(
        description=(
            "Coverage: deel van de inhoud van de referentiebrief dat ook in de "
            "gegenereerde brief terugkomt, van 0 (niets) tot 1 (alles). Hoger is beter."
        ),
    ),
    "readability": MetricConfig(
        max_value=100.0,
        description=(
            "Readability: leesbaarheid van de gegenereerde brief volgens de "
            "Flesch-Douma-score, "
            "van 0 tot 100. Hoe hoger, hoe makkelijker de brief te lezen is."
        ),
    ),
    "bleu_unigram": MetricConfig(
        description=(
            "BLEU-unigram: overeenkomst in losse woorden tussen de gegenereerde brief "
            "en de "
            "referentiebrief (BLEU-1), van 0 tot 1. Hoger betekent dat de brief "
            "meer dezelfde woorden gebruikt."
        ),
    ),
}
CHANGE_HELP = (
    "Het percentage is de verandering ten opzichte van het gemiddelde van de twee "
    "weken ervoor."
)


def get_metric_config(metric_name: str) -> MetricConfig:
    """Return the display configuration of a metric, with defaults for unknown ones.

    Parameters
    ----------
    metric_name : str
        Name of the metric.

    Returns
    -------
    MetricConfig
        Display configuration of the metric.
    """
    return METRIC_CONFIGS.get(metric_name, MetricConfig())


def metric_help(metric_name: str) -> str:
    """Return the hover text of a metric tile: what it means and what the % is.

    Parameters
    ----------
    metric_name : str
        Name of the metric.

    Returns
    -------
    str
        Markdown text in Dutch. Only the explanation of the percentage for metrics
        without a description.
    """
    description = get_metric_config(metric_name).description
    return f"{description}\n\n{CHANGE_HELP}" if description else CHANGE_HELP


def load_results(environment: str) -> pd.DataFrame:
    """Load all metric results joined with their monitoring run.

    Parameters
    ----------
    environment : str
        One of ``ENVIRONMENTS``.

    Returns
    -------
    pd.DataFrame
        One row per metric result, with the run columns ``project``, ``model``,
        ``mlflow_run_id`` and ``created_at``.

    Raises
    ------
    NotImplementedError
        For the PROD environment, which is not connected yet.
    """
    if environment == "MOCK":
        return load_mock_results()
    if environment == "ACC":
        print(f"Loading results from database environment {environment}")
        print(f"os.environ: {os.environ}")
        return load_database_results("ACC")
    raise NotImplementedError(f"Omgeving {environment} is nog niet beschikbaar.")


def load_mock_results() -> pd.DataFrame:
    """Load the mock results from the CSV files in ``MOCK_DIR``.

    Returns
    -------
    pd.DataFrame
        Same columns as ``load_results``.
    """
    runs = pd.read_csv(MOCK_DIR / "monitoring_run.csv", parse_dates=["created_at"])
    # The ids look numeric, but are strings in the database.
    results = pd.read_csv(MOCK_DIR / "metric_result.csv", dtype={"reference_id": str})
    return results.merge(
        runs, left_on="monitoring_run_id", right_on="id", suffixes=("", "_run")
    ).drop(columns="id_run")


def load_database_results(db_env: Literal["PROD", "ACC", "DEBUG"]) -> pd.DataFrame:
    """Load the results from the monitoring database.

    Parameters
    ----------
    db_env : {"PROD", "ACC", "DEBUG"}
        Database environment to read from.

    Returns
    -------
    pd.DataFrame
        Same columns as ``load_results``.
    """
    query = select(
        MetricResultRecord.id,
        MetricResultRecord.monitoring_run_id,
        MetricResultRecord.reference_id,
        MetricResultRecord.metric_name,
        MetricResultRecord.metric_type,
        MetricResultRecord.value,
        MetricResultRecord.department,
        MonitoringRun.project,
        MonitoringRun.model,
        MonitoringRun.mlflow_run_id,
        MonitoringRun.created_at,
    ).join(MonitoringRun, MetricResultRecord.monitoring_run_id == MonitoringRun.id)
    with get_session_factory(db_env)() as session:
        results = pd.read_sql(query, session.connection())
    # read_sql leaves the column as object dtype when the table is empty, which
    # breaks the ``.dt`` accessor in the dashboard.
    results["created_at"] = pd.to_datetime(results["created_at"])
    return results


def filter_results(
    results: pd.DataFrame, project: str, department: str = ALL_DEPARTMENTS
) -> pd.DataFrame:
    """Select one project and department, averaged over patients per run and metric.

    Parameters
    ----------
    results : pd.DataFrame
        Output of ``load_results``.
    project : str
        Project to select.
    department : str
        Department to select, or ``ALL_DEPARTMENTS`` to average over departments.

    Returns
    -------
    pd.DataFrame
        One row per run and metric with the columns ``monitoring_run_id``,
        ``created_at``, ``model``, ``mlflow_run_id``, ``metric_name``, ``value``
        (mean over patients) and ``std`` (standard deviation over patients, NaN for
        a single patient).
    """
    selected = results[(results["project"] == project)]
    if department != ALL_DEPARTMENTS:
        selected = selected[selected["department"] == department]
    # mlflow_run_id is nullable in the database, and groupby drops NaN keys, which
    # would hide runs without an MLflow run.
    selected = selected.assign(mlflow_run_id=selected["mlflow_run_id"].fillna("-"))
    return selected.groupby(
        ["monitoring_run_id", "created_at", "model", "mlflow_run_id", "metric_name"],
        as_index=False,
    ).agg(value=("value", "mean"), std=("value", "std"))


def compare_latest_run(runs: pd.DataFrame) -> pd.DataFrame:
    """Compare the latest run with the mean of the runs in the two weeks before it.

    Parameters
    ----------
    runs : pd.DataFrame
        Output of ``filter_results``.

    Returns
    -------
    pd.DataFrame
        One row per metric of the latest run with the columns ``metric_name``,
        ``value``, ``baseline`` and ``pct_change``. ``baseline`` and ``pct_change``
        are NaN when there are no earlier runs in the window.
    """
    if runs.empty:
        return pd.DataFrame(columns=["metric_name", "value", "baseline", "pct_change"])
    latest_time = runs["created_at"].max()
    latest = runs[runs["created_at"] == latest_time][["metric_name", "value"]]
    window = runs[
        (runs["created_at"] < latest_time)
        & (runs["created_at"] >= latest_time - BASELINE_WINDOW)
    ]
    baseline = window.groupby("metric_name")["value"].mean().rename("baseline")
    comparison = latest.merge(baseline, on="metric_name", how="left")
    comparison["pct_change"] = (
        (comparison["value"] - comparison["baseline"]) / comparison["baseline"] * 100
    )
    return comparison.reset_index(drop=True)


def find_deviations(runs: pd.DataFrame) -> pd.DataFrame:
    """Return the metrics of the latest run that deviate more than the threshold.

    Parameters
    ----------
    runs : pd.DataFrame
        Output of ``filter_results``.

    Returns
    -------
    pd.DataFrame
        Rows of ``compare_latest_run`` whose absolute ``pct_change`` exceeds
        ``DEVIATION_THRESHOLD``.
    """
    comparison = compare_latest_run(runs)
    return comparison[comparison["pct_change"].abs() > DEVIATION_THRESHOLD]


def y_axis_domain(
    values: pd.Series, average: float, max_value: float
) -> tuple[float, float]:
    """Choose a y-axis range that zooms in on the data.

    The range covers all values and the 10% band limits around the average, so the
    green and yellow bands are always fully visible, plus some padding.

    Parameters
    ----------
    values : pd.Series
        Values shown in the chart.
    average : float
        Average of ``values``, the centre of the deviation bands.
    max_value : float
        Highest possible value of the metric; the range never goes beyond it, nor
        below 0.

    Returns
    -------
    tuple[float, float]
        Lower and upper limit of the y-axis. ``(0, max_value)`` when there are no
        values.
    """
    if values.dropna().empty:
        return 0.0, max_value
    outer = abs(average) * BAND_LIMITS[-1] / 100
    low = min(values.min(), average - outer)
    high = max(values.max(), average + outer)
    # Without any spread (one point with value 0) there is nothing to zoom in on.
    padding = (high - low) * AXIS_PADDING if high > low else max_value * AXIS_PADDING
    return max(0.0, low - padding), min(max_value, high + padding)


def deviation_bands(average: float, y_min: float, y_max: float) -> pd.DataFrame:
    """Split the y-axis into zones by their deviation from the period average.

    Parameters
    ----------
    average : float
        Average value of the points in the selected period.
    y_min, y_max : float
        Limits of the y-axis; the outer (red) zones run to these limits.

    Returns
    -------
    pd.DataFrame
        One row per band with the columns ``y_start``, ``y_end`` and ``zone`` (one of
        ``BAND_ZONES``), ordered from bottom to top. Bands outside the y-axis are left
        out. Empty when the average is not positive, because a percentage of it has
        no meaning then.
    """
    if not average > 0:
        return pd.DataFrame(columns=["y_start", "y_end", "zone"])
    inner, outer = (average * limit / 100 for limit in BAND_LIMITS)
    green, yellow, red = BAND_ZONES
    bands = pd.DataFrame(
        [
            (y_min, average - outer, red),
            (average - outer, average - inner, yellow),
            (average - inner, average + inner, green),
            (average + inner, average + outer, yellow),
            (average + outer, y_max, red),
        ],
        columns=["y_start", "y_end", "zone"],
    )
    bands[["y_start", "y_end"]] = bands[["y_start", "y_end"]].clip(y_min, y_max)
    return bands[bands["y_end"] > bands["y_start"]].reset_index(drop=True)
