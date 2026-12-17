import json

import pandas as pd
import pytest

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
    parse_judge_answer,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import GenerationSettings


class FakeLLM:
    """LLM client that returns a fixed answer per response text."""

    def __init__(self, answers: dict[str, str]) -> None:
        self.answers = answers
        self.prompts: list[str] = []

    def complete(self, prompt: str, settings: GenerationSettings) -> str:
        self.prompts.append(prompt)
        return next(a for key, a in self.answers.items() if key in prompt)


def judge_answer(*present: bool) -> str:
    return json.dumps({"facts": [{"fact": "x", "present": p} for p in present]})


def test_parse_judge_answer_fraction() -> None:
    assert parse_judge_answer(judge_answer(True, False, True, True)) == 0.75


def test_parse_judge_answer_strips_markdown_fence() -> None:
    answer = f"```json\n{judge_answer(True, False)}\n```"
    assert parse_judge_answer(answer) == 0.5


@pytest.mark.parametrize(
    "answer",
    [
        "no json here",
        "{not valid json}",
        '{"other": []}',
        '{"facts": []}',
        '{"facts": [{"fact": "x", "present": "yes"}]}',
    ],
)
def test_parse_judge_answer_invalid(answer: str) -> None:
    assert parse_judge_answer(answer) is None


def export_data(*generation_ids: int) -> pd.DataFrame:
    # Integer ids and a reference column, like the output of load_export.
    return pd.DataFrame(
        {
            "generation_id": list(generation_ids),
            "context": [f"context {i}" for i in generation_ids],
            "response": [f"response {i}" for i in generation_ids],
            "reference": [None] * len(generation_ids),
        }
    )


def test_compute_score_per_row() -> None:
    llm = FakeLLM(
        {
            "response 1": judge_answer(True, True),
            "response 2": judge_answer(True, False),
            "response 3": judge_answer(False, False, False, True),
        }
    )

    results = Completeness().compute(export_data(1, 2, 3), llm)

    assert [(r.generation_id, r.value) for r in results] == [
        ("1", 1.0),
        ("2", 0.5),
        ("3", 0.25),
    ]
    assert all(r.metric_name == "completeness" for r in results)
    assert all(r.metric_type == "llm_judge" for r in results)
    assert all(r.department is None for r in results)
    assert "context 1" in llm.prompts[0] and "response 1" in llm.prompts[0]


def test_compute_skips_unparseable_answer() -> None:
    llm = FakeLLM({"response 1": judge_answer(True), "response 2": "garbage"})

    results = Completeness().compute(export_data(1, 2), llm)

    assert [(r.generation_id, r.value) for r in results] == [("1", 1.0)]


def test_compute_without_valid_answers_returns_nothing() -> None:
    llm = FakeLLM({"response 1": "garbage"})

    assert Completeness().compute(export_data(1), llm) == []
