"""Turning per-generation scores into metric results."""

import math
from collections.abc import Callable

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult

GENERATION_ID_COLUMN = "generation_id"
CONTEXT_COLUMN = "context"
RESPONSE_COLUMN = "response"
REFERENCE_COLUMN = "reference"
DEPARTMENT_COLUMN = "department"

type Row = dict[str, str]
type Scores = dict[str, float]


def score_per_generation(
    data: ExportData,
    score_row: Callable[[Row], Scores],
    columns: tuple[str, ...],
) -> list[MetricResult]:
    """Score every generation, giving one result per generation and score name.

    The department is taken from the optional ``department`` column, if filled.
    Generations where one of ``columns`` is absent, missing or blank are skipped,
    which matters for optional columns such as ``reference``. Scores that are NaN
    are skipped too; a row may also leave a score out when it is undefined for it.

    Parameters
    ----------
    data : ExportData
        The export data, one row per generation.
    score_row : Callable[[Row], Scores]
        Function that computes the named scores of one generation, given the
        texts in ``columns``.
    columns : tuple[str, ...]
        Text columns ``score_row`` reads.

    Returns
    -------
    list[MetricResult]
        One result per generation and score name.
    """
    if any(column not in data for column in columns):
        return []

    results: list[MetricResult] = []
    for record in data.to_dict("records"):
        texts = [record[column] for column in columns]
        if not all(isinstance(text, str) and text.strip() for text in texts):
            continue
        row = dict(zip(columns, texts, strict=True))
        department = record.get(DEPARTMENT_COLUMN)
        if not isinstance(department, str) or not department.strip():
            department = None
        for name, value in score_row(row).items():
            if math.isnan(value):
                continue
            results.append(
                MetricResult(
                    metric_name=name,
                    metric_type="simple",
                    value=value,
                    department=department,
                    generation_id=str(record[GENERATION_ID_COLUMN]),
                )
            )
    return results
