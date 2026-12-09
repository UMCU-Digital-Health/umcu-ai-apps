from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from umcu_ai_apps.llm_evaluation.analysis import load_results, summarise
from umcu_ai_apps.llm_evaluation.database.models import (
    AssessmentUsability,
    Base,
    Context,
    EvaluationItem,
    Marking,
    Reference,
    User,
)


def test_load_and_summarise():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    event.listen(
        engine, "connect", lambda con, _: con.execute("ATTACH ':memory:' AS llm_eval")
    )
    Base.metadata.create_all(engine)

    in_period, last_day, too_late = (
        datetime(2026, 1, 10),
        datetime(2026, 1, 31, 23, 0),
        datetime(2026, 2, 1),
    )
    with Session(engine) as session:
        session.add(User(email="a@b.nl"))
        for ref_id, project, department in [
            (1, "p", "d1"),
            (2, "p", "d2"),
            (3, "p", "d1"),
            (4, "other", "d1"),
        ]:
            reference = Reference(ref_id, None, project, department)
            reference.evaluation_item_relation = EvaluationItem("llm", "m")
            reference.context_relation = Context("ctx")
            session.add(reference)
        session.flush()

        def marking(item, marking_type, timestamp, is_severe=False):
            session.add(
                Marking(1, item, item, marking_type, "txt", 0, 3, timestamp, is_severe)
            )

        marking(1, "missing", in_period, is_severe=True)
        marking(1, "missing", last_day)
        marking(1, "error", too_late)  # outside period
        marking(2, "missing", in_period)
        marking(4, "missing", in_period)  # other project
        # Item 3 has no markings but was scored: counts as an item with 0 markings
        session.add(AssessmentUsability(1, 3, 4, None, in_period))
        session.add(AssessmentUsability(1, 1, 2, None, too_late))  # outside period
        session.commit()

    markings, usability = load_results(engine, "p", date(2026, 1, 1), date(2026, 1, 31))
    n_items, summary = summarise(markings, usability)

    assert n_items == 3
    assert usability["usability_score"].tolist() == [4]
    missing = summary.loc["Gemiste informatie"]
    assert missing["Totaal"] == 3
    assert missing["Gemiddeld per item"] == pytest.approx(1)
    assert missing["Gemiddeld ernstig per item"] == pytest.approx(1 / 3)
    assert missing["% ernstig"] == pytest.approx(100 / 3)
    assert summary.loc["Foute informatie", "Totaal"] == 0

    markings, usability = load_results(
        engine, "p", date(2026, 1, 1), date(2026, 1, 31), department="d1"
    )
    assert summarise(markings, usability)[0] == 2
    assert len(markings) == 2
