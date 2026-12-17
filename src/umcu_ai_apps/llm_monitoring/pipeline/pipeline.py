"""Runs all registered metrics on an export and writes the results."""

import asyncio
import logging
from dataclasses import replace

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
    SimpleMetric,
)
from umcu_ai_apps.llm_monitoring.pipeline.writers import (
    write_to_database,
    write_to_mlflow,
)

logger = logging.getLogger(__name__)

# Judge calls mostly wait on the LLM, so they run concurrently; the limit keeps
# the number of open requests within the rate limit of the deployment.
MAX_CONCURRENT_JUDGE_CALLS = 10


def _for_generation(results: list[MetricResult], row: Row) -> list[MetricResult]:
    return [
        replace(
            result,
            generation_id=str(row[GENERATION_ID_COLUMN]),
            department=row.get(DEPARTMENT_COLUMN),
        )
        for result in results
    ]


def _log_failure(name: str, row: Row) -> None:
    # One broken metric should not prevent the other metrics from being reported.
    logger.exception(
        f"Metric {name} failed on generation {row[GENERATION_ID_COLUMN]}, skipping it."
    )


def _run_metric(metric: SimpleMetric, row: Row) -> list[MetricResult]:
    try:
        results = metric.compute(row)
    except Exception:
        _log_failure(metric.name, row)
        return []
    return _for_generation(results, row)


async def _run_judge(
    metric: JudgeMetric, row: Row, llm: LLMClient, limit: asyncio.Semaphore
) -> list[MetricResult]:
    async with limit:
        try:
            results = await metric.compute(row, llm)
        except Exception:
            _log_failure(metric.name, row)
            return []
    return _for_generation(results, row)


async def _run_judges(
    rows: list[Row], metrics: list[JudgeMetric], llm: LLMClient
) -> list[MetricResult]:
    limit = asyncio.Semaphore(MAX_CONCURRENT_JUDGE_CALLS)
    per_call = await asyncio.gather(
        *(_run_judge(metric, row, llm, limit) for row in rows for metric in metrics)
    )
    return [result for results in per_call for result in results]


def _compute(
    rows: list[Row], judge_metrics: list[JudgeMetric], llm: LLMClient | None
) -> list[MetricResult]:
    results: list[MetricResult] = []
    for row in rows:
        for metric in SIMPLE_METRICS:
            results += _run_metric(metric, row)
    if llm is not None:
        results += asyncio.run(_run_judges(rows, judge_metrics, llm))
    return results


def run_pipeline(
    export: ExportInfo,
    session_factory: sessionmaker,
    llm: LLMClient | None = None,
    log_to_mlflow: bool = True,
) -> int:
    """Compute all metrics on an export and write them to MLflow and the database.

    Every metric scores every generation (row) of the export. The judge metrics
    run concurrently, after the simple metrics. Must not be called from a running
    event loop, as it starts its own for the judge metrics.

    Parameters
    ----------
    export : ExportInfo
        The export to compute the metrics on.
    session_factory : sessionmaker
        SQLAlchemy session factory for the monitoring database.
    llm : LLMClient | None
        Connection to the LLM used by judge metrics. If None, judge metrics are
        skipped.
    log_to_mlflow : bool
        Whether to log the results to MLflow as well. If False, they are only
        written to the database.

    Returns
    -------
    int
        Id of the stored monitoring run.
    """
    rows: list[Row] = load_export(export).to_dict("records")

    judge_metrics: list[JudgeMetric] = [] if llm is None else JUDGE_METRICS
    if llm is None:
        logger.warning("No LLM client configured, skipping judge metrics.")

    if not log_to_mlflow:
        results = _compute(rows, judge_metrics, llm)
        return write_to_database(results, export, None, session_factory)

    # The whole computation runs inside the MLflow run so that the autologged
    # traces of judge metrics are linked to the same run as the metric values.
    with mlflow.start_run(
        tags={"project": export.project, "model": export.model}
    ) as run:
        results = _compute(rows, judge_metrics, llm)
        write_to_mlflow(results, judge_metrics)

    return write_to_database(results, export, run.info.run_id, session_factory)
