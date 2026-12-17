import asyncio
import json

import pytest

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.faithfulness import (
    Faithfulness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.medical_device import (
    MedicalDeviceCheck,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.relevance import Relevance
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.scoring import (
    count_statements,
    parse_judge_answer,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    JudgeMetric,
    MetricResult,
)

JUDGES: list[JudgeMetric] = [Completeness(), Faithfulness(), Relevance()]
ROW = {"generation_id": 1, "context": "context 1", "response": "response 1"}


class FakeLLM:
    """LLM client that returns a fixed answer and records the prompts."""

    def __init__(self, answer: str) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    async def complete(self, prompt: str, settings: GenerationSettings) -> str:
        self.prompts.append(prompt)
        return self.answer


def judge_answer(score: object) -> str:
    return json.dumps({"justification": "x", "score": score})


@pytest.mark.parametrize(("score", "expected"), [(0.75, 0.75), (1, 1.0), (0, 0.0)])
def test_parse_judge_answer_score(score: float, expected: float) -> None:
    assert parse_judge_answer(judge_answer(score)) == expected


def test_parse_judge_answer_strips_markdown_fence() -> None:
    assert parse_judge_answer(f"```json\n{judge_answer(0.5)}\n```") == 0.5


@pytest.mark.parametrize(
    "answer",
    [
        "no json here",
        "{not valid json}",
        '{"justification": "x"}',
        judge_answer("0.5"),
        judge_answer(True),
        judge_answer(None),
        judge_answer(1.5),
        judge_answer(-0.25),
    ],
)
def test_parse_judge_answer_invalid(answer: str) -> None:
    assert parse_judge_answer(answer) is None


@pytest.mark.parametrize("metric", JUDGES, ids=lambda m: m.name)
def test_compute_per_generation(metric: JudgeMetric) -> None:
    llm = FakeLLM(judge_answer(0.75))

    results = asyncio.run(metric.compute(ROW, llm))

    assert results == [MetricResult(metric.name, "llm_judge", 0.75)]
    assert "context 1" in llm.prompts[0] and "response 1" in llm.prompts[0]
    assert '{\n  "justification": "...",\n  "score": 0.00\n}' in llm.prompts[0]


@pytest.mark.parametrize("metric", JUDGES, ids=lambda m: m.name)
def test_compute_raises_on_unparseable_answer(metric: JudgeMetric) -> None:
    with pytest.raises(ValueError, match=metric.name):
        asyncio.run(metric.compute(ROW, FakeLLM("garbage")))


def statements_answer(count: int) -> str:
    statements = [{"statement": f"s{i}", "reason": "r"} for i in range(count)]
    return json.dumps({"statements": statements})


@pytest.mark.parametrize("count", [0, 2])
def test_count_statements(count: int) -> None:
    assert count_statements(f"```json\n{statements_answer(count)}\n```") == count


@pytest.mark.parametrize(
    "answer", ["no json here", '{"other": []}', '{"statements": "none"}']
)
def test_count_statements_invalid(answer: str) -> None:
    assert count_statements(answer) is None


def test_medical_device_check_counts_decision_support() -> None:
    llm = FakeLLM(statements_answer(2))

    results = asyncio.run(MedicalDeviceCheck().compute(ROW, llm))

    assert results == [MetricResult("medical_device_check", "llm_judge", 2.0)]
    assert "context 1" in llm.prompts[0] and "response 1" in llm.prompts[0]
    assert '{"statements": [{"statement": "<the statement' in llm.prompts[0]


def test_medical_device_check_raises_on_unparseable_answer() -> None:
    with pytest.raises(ValueError, match="medical_device_check"):
        asyncio.run(MedicalDeviceCheck().compute(ROW, FakeLLM(judge_answer(0.5))))
