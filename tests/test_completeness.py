import json

import pytest

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
    parse_judge_answer,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    MetricResult,
)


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


def test_compute_per_generation() -> None:
    llm = FakeLLM({"response 1": judge_answer(True, False, True, True)})

    results = Completeness().compute(
        {"generation_id": 1, "context": "context 1", "response": "response 1"}, llm
    )

    assert results == [MetricResult("completeness", "llm_judge", 0.75)]
    assert "context 1" in llm.prompts[0] and "response 1" in llm.prompts[0]


def test_compute_raises_on_unparseable_answer() -> None:
    row = {"generation_id": 1, "context": "context 1", "response": "response 1"}

    with pytest.raises(ValueError):
        Completeness().compute(row, FakeLLM({"response 1": "garbage"}))
