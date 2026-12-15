"""Queries and aggregations for analysing the LLM evaluation results.

Used by ``notebooks/llm_evaluation_analysis.ipynb``. Requires pandas (dev dependency).
"""

from datetime import date, datetime, time, timedelta

import pandas as pd
from sqlalchemy import Engine, select

from umcu_ai_apps.llm_evaluation.database.models import (
    AssessmentUsability,
    EvaluationItem,
    Marking,
    Reference,
)

MARKING_TYPES = {
    "missing": "Gemiste informatie",
    "error": "Foute informatie",
    "trivial": "Triviale informatie",
    "wording": "Verkeerde formulering",
}


def load_results(
    engine: Engine,
    project: str,
    start: date,
    end: date,
    department: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the markings and usability scores made in a period for a project.

    Parameters
    ----------
    engine : Engine
        Engine connected to the evaluation database.
    project : str
        Project to select.
    start, end : date
        Period to select on the timestamp of the marking / usability score.
        Both dates are inclusive.
    department : str | None
        Department to select, or ``None`` for all departments.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        The markings and the usability scores, one row each.
    """
    period_start = datetime.combine(start, time.min)
    period_end = datetime.combine(end + timedelta(days=1), time.min)

    def load(
        table: type[Marking] | type[AssessmentUsability], *columns
    ) -> pd.DataFrame:
        stmt = (
            select(Reference.reference_id, table.evaluation_item_id, *columns)
            .select_from(table)
            .join(EvaluationItem)
            .join(Reference)
            .where(
                Reference.project == project,
                table.timestamp >= period_start,
                table.timestamp < period_end,
            )
            .order_by(Reference.reference_id)
        )
        if department is not None:
            stmt = stmt.where(Reference.department == department)
        return pd.read_sql(stmt, engine)

    markings = load(
        Marking,
        Marking.marking_type,
        Marking.marking_text,
        Marking.comment,
        Marking.is_severe,
    )
    usability = load(AssessmentUsability, AssessmentUsability.usability_score)
    return markings, usability


def summarise(
    markings: pd.DataFrame, usability: pd.DataFrame
) -> tuple[int, pd.DataFrame]:
    """Count the evaluated items and average the markings per type over them.

    An item counts as evaluated if it has at least one marking or a usability
    score, so items that were scored without any marking count as zero markings.

    Returns
    -------
    tuple[int, pd.DataFrame]
        The number of evaluated items and a table with one row per marking type.
    """
    n_items = pd.concat(
        [markings["evaluation_item_id"], usability["evaluation_item_id"]]
    ).nunique()
    counts = (
        markings.groupby("marking_type")["is_severe"]
        .agg(total="size", severe="sum")
        .reindex(list(MARKING_TYPES), fill_value=0)
        .astype(int)
    )
    summary = pd.DataFrame(
        {
            "Totaal": counts["total"],
            "Gemiddeld per item": counts["total"] / n_items,
            "Totaal ernstig": counts["severe"],
            "Gemiddeld ernstig per item": counts["severe"] / n_items,
            "% ernstig": 100 * counts["severe"] / counts["total"],
        }
    )
    summary.index = summary.index.map(MARKING_TYPES).rename("Type markering")
    return n_items, summary
