import json

import mlflow
import pandas as pd
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.database.models import (
    Base,
    MetricResultRecord,
    MonitoringRun,
)
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.writers import (
    write_to_database,
    write_to_mlflow,
)


@pytest.fixture
def session_factory() -> sessionmaker:
    # SQLite has no schemas, as in the DEBUG database of get_engine.
    schema_map = {"schema_translate_map": {"llm_monitoring": None}}
    engine = create_engine("sqlite://", execution_options=schema_map)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


@pytest.fixture
def export() -> ExportInfo:
    return ExportInfo(source=pd.DataFrame(), project="ontslagbrief", model="gpt")


def test_write_to_database_stores_run_and_results(session_factory, export):
    results = [
        MetricResult("bleu", "simple", 12.5, generation_id="1"),
        MetricResult("bleu", "simple", 8.0, generation_id="2"),
        MetricResult("completeness", "llm_judge", 0.8, department="ORT"),
    ]

    run_id = write_to_database(results, export, "mlflow-run", session_factory)

    with session_factory() as session:
        run = session.get(MonitoringRun, run_id)
        records = session.scalars(select(MetricResultRecord)).all()
        assert run is not None
        assert (run.project, run.model, run.mlflow_run_id) == (
            "ontslagbrief",
            "gpt",
            "mlflow-run",
        )
        assert {
            (r.monitoring_run_id, r.metric_name, r.value, r.reference_id, r.department)
            for r in records
        } == {
            (run_id, "bleu", 12.5, "1", None),
            (run_id, "bleu", 8.0, "2", None),
            (run_id, "completeness", 0.8, None, "ORT"),
        }


def test_write_to_database_keeps_runs_apart(session_factory, export):
    first = write_to_database(
        [MetricResult("bleu", "simple", 1.0, generation_id="1")],
        export,
        None,
        session_factory,
    )
    second = write_to_database([], export, None, session_factory)

    with session_factory() as session:
        runs = session.scalars(select(MonitoringRun)).all()
        records = session.scalars(select(MetricResultRecord)).all()
        assert first != second
        assert len(runs) == 2
        assert [r.monitoring_run_id for r in records] == [first]


def test_write_to_mlflow_logs_metrics_table_and_judges(tmp_path, monkeypatch):
    # MLflow puts the artifacts in ./mlruns, so keep them out of the repository.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{tmp_path / 'mlflow.db'}")
    mlflow.set_experiment("test")
    results = [
        MetricResult("bleu", "simple", 12.5, generation_id="1"),
        MetricResult("bleu", "simple", 8.0, generation_id="2"),
        MetricResult("completeness", "llm_judge", 0.8, department="ORT"),
    ]

    with mlflow.start_run() as run:
        write_to_mlflow(results, [Completeness()])

    logged = mlflow.get_run(run.info.run_id)
    assert logged.data.metrics == {"bleu_mean": 10.25, "completeness_mean": 0.8}
    artifacts = tmp_path / "artifacts"
    mlflow.artifacts.download_artifacts(run_id=run.info.run_id, dst_path=str(artifacts))
    table = json.loads((artifacts / "metric_results.json").read_text())
    assert len(table["data"]) == 3
    assert (artifacts / "judges/completeness/prompt_template.txt").read_text() == (
        Completeness().prompt_template
    )
    settings = json.loads((artifacts / "judges/completeness/settings.json").read_text())
    assert settings["model"] == Completeness().settings.model
