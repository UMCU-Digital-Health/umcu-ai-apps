"""Writing metric results to MLflow and the monitoring database."""

from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    MetricResult,
)


def write_to_mlflow(
    results: list[MetricResult], judge_metrics: list[JudgeMetric]
) -> None:
    """Log metric results, and the prompts and settings of judge metrics, to MLflow.

    Must be called inside an active MLflow run, which ``run_pipeline`` starts.

    Parameters
    ----------
    results : list[MetricResult]
        The computed metric values.
    judge_metrics : list[JudgeMetric]
        The judge metrics that were run, whose prompts and settings are logged.
    """
    raise NotImplementedError


def write_to_database(
    results: list[MetricResult],
    export: ExportInfo,
    mlflow_run_id: str,
    session_factory: sessionmaker,
) -> None:
    """Store a monitoring run and its metric results in the monitoring database.

    Parameters
    ----------
    results : list[MetricResult]
        The computed metric values.
    export : ExportInfo
        The export the metrics were computed on.
    mlflow_run_id : str
        Id of the MLflow run the results were logged to.
    session_factory : sessionmaker
        SQLAlchemy session factory for the monitoring database.
    """
    raise NotImplementedError
