"""Scoring shared by the judge metrics, whose judges answer with JSON."""

import json
from collections.abc import Callable
from typing import Any

from umcu_ai_apps.llm_monitoring.pipeline.data import CONTEXT_COLUMN, RESPONSE_COLUMN
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    LLMClient,
    MetricResult,
    Row,
)


def _load_json(answer: str) -> dict[str, Any] | None:
    # Judges often wrap JSON in markdown fences or add text around it.
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        data = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_judge_answer(answer: str) -> float | None:
    """Turn the judge's answer into its score.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain JSON with a
        ``justification`` and a ``score``.

    Returns
    -------
    float | None
        The score, or None if the answer cannot be parsed or the score is not a
        number between 0 and 1.
    """
    score = (_load_json(answer) or {}).get("score")
    # JSON true and false load as bool, which Python treats as a number.
    if isinstance(score, bool) or not isinstance(score, int | float):
        return None
    return float(score) if 0 <= score <= 1 else None


def count_statements(answer: str) -> float | None:
    """Count the statements the judge lists in its answer.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain JSON with a list of
        ``statements``.

    Returns
    -------
    float | None
        The number of statements, or None if the answer cannot be parsed or has no
        list of statements.
    """
    statements = (_load_json(answer) or {}).get("statements")
    return float(len(statements)) if isinstance(statements, list) else None


async def judge(
    metric: JudgeMetric,
    row: Row,
    llm: LLMClient,
    parse: Callable[[str], float | None] = parse_judge_answer,
) -> list[MetricResult]:
    """Let the LLM score one generation with the prompt and settings of a metric.

    Parameters
    ----------
    metric : JudgeMetric
        The metric whose ``prompt_template``, ``settings`` and ``name`` are used.
    row : Row
        The generation, by column name.
    llm : LLMClient
        Connection to the LLM that acts as judge.
    parse : Callable[[str], float | None]
        Turns the answer of the judge into the metric value, or None if it cannot.

    Returns
    -------
    list[MetricResult]
        The score of the generation.

    Raises
    ------
    ValueError
        If the answer of the judge cannot be turned into a score.
    """
    prompt = metric.prompt_template.format(
        original_text=row[CONTEXT_COLUMN], generated_summary=row[RESPONSE_COLUMN]
    )
    score = parse(await llm.complete(prompt, metric.settings))
    # The answer itself is not in the message, as it may contain patient data.
    if score is None:
        raise ValueError(f"Could not parse the {metric.name} judgement.")
    return [MetricResult(metric.name, "llm_judge", score)]
