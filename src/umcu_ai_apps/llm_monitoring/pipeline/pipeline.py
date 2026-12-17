"""Runs all registered metrics on an export and writes the results."""

import asyncio
import logging
from typing import Literal

import mlflow
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    ExportInfo,
    Generation,
    load_export,
    to_generations,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics import JUDGE_METRICS, SIMPLE_METRICS
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    LLMClient,
    MetricResult,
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


def _results(
    values: dict[str, float],
    metric_type: Literal["simple", "llm_judge"],
    generation: Generation,
) -> list[MetricResult]:
    return [
        MetricResult(
            name,
            metric_type,
            value,
            department=generation.department,
            generation_id=generation.generation_id,
        )
        for name, value in values.items()
    ]


def _log_failure(name: str, generation: Generation) -> None:
    # One broken metric should not prevent the other metrics from being reported.
    logger.exception(
        f"Metric {name} failed on generation {generation.generation_id}, skipping it."
    )


def _run_metric(metric: SimpleMetric, generation: Generation) -> list[MetricResult]:
    try:
        values = metric.compute(generation)
    except Exception:
        _log_failure(metric.name, generation)
        return []
    return _results(values, "simple", generation)


async def _run_judge(
    metric: JudgeMetric,
    generation: Generation,
    llm: LLMClient,
    limit: asyncio.Semaphore,
) -> list[MetricResult]:
    async with limit:
        try:
            value = await metric.compute(generation, llm)
        except Exception:
            _log_failure(metric.name, generation)
            return []
    return _results({metric.name: value}, "llm_judge", generation)


async def _run_judges(
    generations: list[Generation], metrics: list[JudgeMetric], llm: LLMClient
) -> list[MetricResult]:
    limit = asyncio.Semaphore(MAX_CONCURRENT_JUDGE_CALLS)
    per_call = await asyncio.gather(
        *(
            _run_judge(metric, generation, llm, limit)
            for generation in generations
            for metric in metrics
        )
    )
    return [result for results in per_call for result in results]


def run_pipeline(
    export: ExportInfo,
    session_factory: sessionmaker,
    llm: LLMClient | None = None,
) -> None:
    """Compute all metrics on an export and write them to MLflow and the database.

    Every metric scores every generation of the export. The judge metrics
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
    """
    generations = to_generations(load_export(export))

    # The whole computation runs inside the MLflow run so that the autologged
    # traces of judge metrics are linked to the same run as the metric values.
    with mlflow.start_run(
        tags={"project": export.project, "model": export.model}
    ) as run:
        results: list[MetricResult] = []
        for generation in generations:
            for metric in SIMPLE_METRICS:
                results += _run_metric(metric, generation)
        judge_metrics: list[JudgeMetric] = []
        if llm is None:
            logger.warning("No LLM client configured, skipping judge metrics.")
        else:
            judge_metrics = JUDGE_METRICS
            results += asyncio.run(_run_judges(generations, judge_metrics, llm))

        write_to_mlflow(results, judge_metrics)
        write_to_database(results, export, run.info.run_id, session_factory)
