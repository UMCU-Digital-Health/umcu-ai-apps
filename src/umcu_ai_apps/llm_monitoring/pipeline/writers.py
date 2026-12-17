"""Writing metric results to MLflow and the monitoring database."""

import logging

from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.database.models import (
    MetricResultRecord,
    MonitoringRun,
)
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    MetricResult,
)

logger = logging.getLogger(__name__)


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
    # TODO: log the results, and the prompts and settings of the judge metrics.
    pass


def write_to_database(
    results: list[MetricResult],
    export: ExportInfo,
    mlflow_run_id: str | None,
    session_factory: sessionmaker,
) -> int:
    """Store a monitoring run and its metric results in the monitoring database.

    The run and its results are stored in one transaction, so a failure leaves no
    run without results behind.

    Parameters
    ----------
    results : list[MetricResult]
        The computed metric values.
    export : ExportInfo
        The export the metrics were computed on.
    mlflow_run_id : str | None
        Id of the MLflow run the results were logged to, or None if they were not
        logged to MLflow.
    session_factory : sessionmaker
        SQLAlchemy session factory for the monitoring database.

    Returns
    -------
    int
        Id of the stored monitoring run.
    """
    run = MonitoringRun(
        project=export.project, model=export.model, mlflow_run_id=mlflow_run_id
    )
    run.metric_results_relation = [
        MetricResultRecord(
            metric_name=result.metric_name,
            metric_type=result.metric_type,
            value=result.value,
            department=result.department,
            reference_id=result.generation_id,
        )
        for result in results
    ]
    with session_factory() as session, session.begin():
        session.add(run)
        session.flush()
        run_id = run.id

    logger.info(f"Stored monitoring run {run_id} with {len(results)} metric results.")
    return run_id
