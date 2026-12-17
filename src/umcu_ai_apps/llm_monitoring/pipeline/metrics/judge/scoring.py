"""Scoring shared by the judge metrics, whose judges all answer with a score."""

import json

from umcu_ai_apps.llm_monitoring.pipeline.data import CONTEXT_COLUMN, RESPONSE_COLUMN
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    LLMClient,
    MetricResult,
    Row,
)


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
    # Judges often wrap JSON in markdown fences or add text around it.
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        score = json.loads(answer[start : end + 1])["score"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    # JSON true and false load as bool, which Python treats as a number.
    if isinstance(score, bool) or not isinstance(score, int | float):
        return None
    return float(score) if 0 <= score <= 1 else None


async def judge(metric: JudgeMetric, row: Row, llm: LLMClient) -> list[MetricResult]:
    """Let the LLM score one generation with the prompt and settings of a metric.

    Parameters
    ----------
    metric : JudgeMetric
        The metric whose ``prompt_template``, ``settings`` and ``name`` are used.
    row : Row
        The generation, by column name.
    llm : LLMClient
        Connection to the LLM that acts as judge.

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
    score = parse_judge_answer(await llm.complete(prompt, metric.settings))
    # The answer itself is not in the message, as it may contain patient data.
    if score is None:
        raise ValueError(f"Could not parse the {metric.name} judgement.")
    return [MetricResult(metric.name, "llm_judge", score)]
