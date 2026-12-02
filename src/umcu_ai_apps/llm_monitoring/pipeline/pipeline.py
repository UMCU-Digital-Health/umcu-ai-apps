"""Runs all registered metrics on an export and writes the results."""

import logging
from collections.abc import Callable
from functools import partial

import mlflow
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo, load_export
from umcu_ai_apps.llm_monitoring.pipeline.metrics import JUDGE_METRICS, SIMPLE_METRICS
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    LLMClient,
    MetricResult,
)
from umcu_ai_apps.llm_monitoring.pipeline.writers import (
    write_to_database,
    write_to_mlflow,
)

logger = logging.getLogger(__name__)


def _run_metric(
    name: str, compute: Callable[[], list[MetricResult]]
) -> list[MetricResult]:
    # One broken metric should not prevent the other metrics from being reported.
    try:
        return compute()
    except Exception:
        logger.exception(f"Metric {name} failed, skipping it.")
        return []


def run_pipeline(
    export: ExportInfo,
    session_factory: sessionmaker,
    llm: LLMClient | None = None,
) -> None:
    """Compute all metrics on an export and write them to MLflow and the database.

    Parameters
    ----------
    export : ExportInfo
        The export to compute the metrics on.
    session_factory : sessionmaker
        SQLAlchemy session factory for the monitoring database.
    llm : LLMClient | None
        Connection to the LLM used by judge metrics. If None, judge metrics are
        skipped.
    """
    data = load_export(export)

    # The whole computation runs inside the MLflow run so that the autologged
    # traces of judge metrics are linked to the same run as the metric values.
    with mlflow.start_run(
        tags={"project": export.project, "model": export.model}
    ) as run:
        results: list[MetricResult] = []
        for metric in SIMPLE_METRICS:
            results += _run_metric(metric.name, partial(metric.compute, data))

        judge_metrics: list[JudgeMetric] = []
        if llm is None:
            logger.warning("No LLM client configured, skipping judge metrics.")
        else:
            judge_metrics = JUDGE_METRICS
            for metric in judge_metrics:
                results += _run_metric(metric.name, partial(metric.compute, data, llm))

        write_to_mlflow(results, judge_metrics)

    write_to_database(results, export, run.info.run_id, session_factory)
