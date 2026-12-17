import json

import pandas as pd
import pytest

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.decision_support import (
    ClinicalDecisionSupport,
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


def judge_answer(n_statements: int) -> str:
    statements = [{"statement": "x", "reason": "y"}] * n_statements
    return json.dumps({"statements": statements})


@pytest.mark.parametrize(("n", "expected"), [(0, 0.0), (1, 1.0), (3, 1.0)])
def test_parse_judge_answer(n: int, expected: float) -> None:
    assert parse_judge_answer(judge_answer(n)) == expected


def test_parse_judge_answer_strips_markdown_fence() -> None:
    assert parse_judge_answer(f"```json\n{judge_answer(1)}\n```") == 1.0


@pytest.mark.parametrize(
    "answer",
    ["no json here", "{not valid json}", '{"other": []}', '{"statements": "none"}'],
)
def test_parse_judge_answer_invalid(answer: str) -> None:
    assert parse_judge_answer(answer) is None


def export_data(*generation_ids: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "generation_id": list(generation_ids),
            "context": [f"context {i}" for i in generation_ids],
            "response": [f"response {i}" for i in generation_ids],
            "reference": [None] * len(generation_ids),
        }
    )


def test_compute_score_per_row_and_skips_unparseable() -> None:
    llm = FakeLLM(
        {
            "response 1": judge_answer(0),
            "response 2": judge_answer(2),
            "response 3": "garbage",
        }
    )

    results = ClinicalDecisionSupport().compute(export_data(1, 2, 3), llm)

    assert [(r.generation_id, r.value) for r in results] == [("1", 0.0), ("2", 1.0)]
    assert all(r.metric_name == "clinical_decision_support" for r in results)
    assert all(r.metric_type == "llm_judge" for r in results)
    assert "context 1" in llm.prompts[0] and "response 1" in llm.prompts[0]
