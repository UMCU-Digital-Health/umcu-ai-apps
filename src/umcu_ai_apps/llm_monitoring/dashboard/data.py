"""Loading and comparing monitoring results for the monitoring dashboard."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

MOCK_DIR = Path(__file__).parents[4] / "data" / "processed" / "mock_data"
ENVIRONMENTS = ["MOCK", "ACC", "PROD"]
PROJECTS = ["ontslagbrieven", "shiftsync", "consultvoorbereiding", "patientbrieven"]
# shortcut: only one model is monitored per project for now; make it a filter once
# projects compare models.
MODEL = "gpt-4o"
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
        For the ACC and PROD environments, which are not connected yet.
    """
    if environment != "MOCK":
        raise NotImplementedError(f"Omgeving {environment} is nog niet beschikbaar.")
    runs = pd.read_csv(MOCK_DIR / "monitoring_run.csv", parse_dates=["created_at"])
    results = pd.read_csv(MOCK_DIR / "metric_result.csv")
    return results.merge(
        runs, left_on="monitoring_run_id", right_on="id", suffixes=("", "_run")
    ).drop(columns="id_run")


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
    selected = results[(results["project"] == project) & (results["model"] == MODEL)]
    if department != ALL_DEPARTMENTS:
        selected = selected[selected["department"] == department]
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
