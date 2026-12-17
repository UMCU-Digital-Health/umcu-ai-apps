import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from types import SimpleNamespace

import pandas as pd
import pytest
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline import pipeline
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
    Row,
)


@dataclass(frozen=True)
class ParseText:
    name: str = "parse_text"

    def compute(self, row: Row) -> list[MetricResult]:
        return [MetricResult("value", "simple", float(row["response"]))]


@dataclass(frozen=True)
class Failing:
    name: str = "failing"

    def compute(self, row: Row) -> list[MetricResult]:
        raise RuntimeError("broken metric")


@dataclass(frozen=True)
class EchoJudge:
    name: str = "echo_judge"
    prompt_template: str = "{response}"
    settings: GenerationSettings = GenerationSettings(model="fake")

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        answer = await llm.complete(row["response"], self.settings)
        return [MetricResult("judged", "llm_judge", float(answer))]


@dataclass(frozen=True)
class FailingJudge:
    name: str = "failing_judge"
    prompt_template: str = ""
    settings: GenerationSettings = GenerationSettings(model="fake")

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        raise ValueError("unparseable judgement")


class EchoLLM:
    def __init__(self) -> None:
        self.open_calls = 0
        self.max_open_calls = 0

    async def complete(self, prompt: str, settings: GenerationSettings) -> str:
        self.open_calls += 1
        self.max_open_calls = max(self.max_open_calls, self.open_calls)
        await asyncio.sleep(0.01)
        self.open_calls -= 1
        return prompt


@pytest.fixture
def stored(monkeypatch) -> list[MetricResult]:
    """Run the pipeline without MLflow and database; collect the stored results."""
    data = pd.DataFrame(
        {
            "generation_id": [1, 2, 3],
            "context": ["c", "c", "c"],
            "response": ["1", "2", "3"],
            "department": ["ORT", "ORT", "ORT"],
        }
    )
    results: list[MetricResult] = []

    @contextmanager
    def start_run(**kwargs):
        yield SimpleNamespace(info=SimpleNamespace(run_id="run"))

    monkeypatch.setattr(pipeline, "load_export", lambda export: data)
    monkeypatch.setattr(pipeline.mlflow, "start_run", start_run)
    monkeypatch.setattr(pipeline, "write_to_mlflow", lambda *args: None)
    monkeypatch.setattr(
        pipeline, "write_to_database", lambda res, *args: results.extend(res)
    )
    monkeypatch.setattr(pipeline, "SIMPLE_METRICS", [Failing(), ParseText()])
    monkeypatch.setattr(pipeline, "JUDGE_METRICS", [FailingJudge(), EchoJudge()])
    return results


def run(llm: LLMClient | None) -> None:
    export = ExportInfo(source=pd.DataFrame(), project="p", model="m")
    pipeline.run_pipeline(export, sessionmaker(), llm=llm)


def test_run_pipeline_scores_each_generation_with_each_metric(stored):
    run(EchoLLM())

    assert [(r.generation_id, r.metric_name, r.value) for r in stored] == [
        ("1", "value", 1.0),
        ("2", "value", 2.0),
        ("3", "value", 3.0),
        ("1", "judged", 1.0),
        ("2", "judged", 2.0),
        ("3", "judged", 3.0),
    ]
    assert [r.metric_type for r in stored] == ["simple"] * 3 + ["llm_judge"] * 3
    assert all(r.department == "ORT" for r in stored)


def test_run_pipeline_skips_judge_metrics_without_llm(stored):
    run(None)

    assert {r.metric_type for r in stored} == {"simple"}


def test_run_pipeline_runs_judge_calls_concurrently_within_limit(stored, monkeypatch):
    monkeypatch.setattr(pipeline, "MAX_CONCURRENT_JUDGE_CALLS", 2)
    llm = EchoLLM()

    run(llm)

    assert llm.max_open_calls == 2


def test_run_pipeline_without_mlflow_writes_only_to_database(stored, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("MLflow must not be used")

    mlflow_run_ids = []
    monkeypatch.setattr(pipeline.mlflow, "start_run", fail)
    monkeypatch.setattr(pipeline, "write_to_mlflow", fail)
    monkeypatch.setattr(
        pipeline,
        "write_to_database",
        lambda res, export, run_id, factory: mlflow_run_ids.append(run_id) or 7,
    )

    export = ExportInfo(source=pd.DataFrame(), project="p", model="m")
    run_id = pipeline.run_pipeline(export, sessionmaker(), log_to_mlflow=False)

    assert run_id == 7
    assert mlflow_run_ids == [None]
