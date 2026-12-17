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


@dataclass(frozen=True)
class MetricConfig:
    """How a metric is displayed.

    Attributes
    ----------
    higher_is_better : bool
        Whether an increase is shown in green.
    max_value : float
        Upper limit of the y-axis.
    """

    higher_is_better: bool = True
    max_value: float = 1.0


# Compression is the length of the response relative to the reference: a shorter
# letter with the same content counts as better.
METRIC_CONFIGS = {
    "compression": MetricConfig(higher_is_better=False),
    "coverage": MetricConfig(),
    "readability": MetricConfig(max_value=100.0),
    "bleu_unigram": MetricConfig(),
}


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
    results = pd.read_csv(MOCK_DIR / "metric_result.csv")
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
    """Select one project and department, averaged per run and metric.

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
        ``created_at``, ``model``, ``mlflow_run_id``, ``metric_name`` and ``value``.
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
    )["value"].mean()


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
