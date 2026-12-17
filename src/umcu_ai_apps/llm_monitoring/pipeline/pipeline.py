"""Runs all registered metrics on an export and writes the results."""

import logging
from collections.abc import Callable
from dataclasses import replace
from functools import partial

import mlflow
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    DEPARTMENT_COLUMN,
    GENERATION_ID_COLUMN,
    ExportInfo,
    load_export,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics import JUDGE_METRICS, SIMPLE_METRICS
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    LLMClient,
    MetricResult,
    Row,
)
from umcu_ai_apps.llm_monitoring.pipeline.writers import (
    write_to_database,
    write_to_mlflow,
)

logger = logging.getLogger(__name__)


def _run_metric(
    name: str, row: Row, compute: Callable[[], list[MetricResult]]
) -> list[MetricResult]:
    # One broken metric should not prevent the other metrics from being reported.
    try:
        results = compute()
    except Exception:
        logger.exception(
            f"Metric {name} failed on generation {row[GENERATION_ID_COLUMN]}, "
            "skipping it."
        )
        return []
    return [
        replace(
            result,
            generation_id=str(row[GENERATION_ID_COLUMN]),
            department=row.get(DEPARTMENT_COLUMN),
        )
        for result in results
    ]


def run_pipeline(
    export: ExportInfo,
    session_factory: sessionmaker,
    llm: LLMClient | None = None,
) -> None:
    """Compute all metrics on an export and write them to MLflow and the database.

    Every metric scores every generation (row) of the export.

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

    judge_metrics: list[JudgeMetric] = [] if llm is None else JUDGE_METRICS
    if llm is None:
        logger.warning("No LLM client configured, skipping judge metrics.")

    # The whole computation runs inside the MLflow run so that the autologged
    # traces of judge metrics are linked to the same run as the metric values.
    with mlflow.start_run(
        tags={"project": export.project, "model": export.model}
    ) as run:
        results: list[MetricResult] = []
        for row in data.to_dict("records"):
            for metric in SIMPLE_METRICS:
                results += _run_metric(metric.name, row, partial(metric.compute, row))
            if llm is not None:
                for metric in judge_metrics:
                    results += _run_metric(
                        metric.name, row, partial(metric.compute, row, llm)
                    )

        write_to_mlflow(results, judge_metrics)

    write_to_database(results, export, run.info.run_id, session_factory)
