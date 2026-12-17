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

    def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        answer = llm.complete(row["response"], self.settings)
        return [MetricResult("judged", "llm_judge", float(answer))]


class EchoLLM:
    def complete(self, prompt: str, settings: GenerationSettings) -> str:
        return prompt


@pytest.fixture
def stored(monkeypatch) -> list[MetricResult]:
    """Run the pipeline without MLflow and database; collect the stored results."""
    data = pd.DataFrame(
        {
            "generation_id": [1, 2],
            "context": ["c", "c"],
            "response": ["1", "2"],
            "department": ["ORT", "ORT"],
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
    monkeypatch.setattr(pipeline, "JUDGE_METRICS", [EchoJudge()])
    return results


def run(llm: LLMClient | None) -> None:
    export = ExportInfo(source=pd.DataFrame(), project="p", model="m")
    pipeline.run_pipeline(export, sessionmaker(), llm=llm)


def test_run_pipeline_scores_each_generation_with_each_metric(stored):
    run(EchoLLM())

    assert [(r.generation_id, r.metric_name, r.value) for r in stored] == [
        ("1", "value", 1.0),
        ("1", "judged", 1.0),
        ("2", "value", 2.0),
        ("2", "judged", 2.0),
    ]
    assert [r.metric_type for r in stored] == ["simple", "llm_judge"] * 2
    assert all(r.department == "ORT" for r in stored)


def test_run_pipeline_skips_judge_metrics_without_llm(stored):
    run(None)

    assert {r.metric_type for r in stored} == {"simple"}
