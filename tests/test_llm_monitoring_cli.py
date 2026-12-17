from pathlib import Path

import mlflow
import pytest

from umcu_ai_apps.llm_monitoring.pipeline import cli
from umcu_ai_apps.llm_monitoring.pipeline.cli import set_experiment
from umcu_ai_apps.llm_monitoring.settings import MLflowSettings


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MLflowSettings:
    # The database lives in a subfolder, so its mlruns differs from ./mlruns.
    monkeypatch.chdir(tmp_path)
    (tmp_path / "store").mkdir()
    db = tmp_path / "store" / "mlflow.db"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{db}")
    monkeypatch.setenv("MLFLOW_EXPERIMENT_NAME", "test")
    return MLflowSettings()


def test_set_experiment_stores_artifacts_next_to_database(
    settings: MLflowSettings, tmp_path: Path
) -> None:
    set_experiment(settings)
    set_experiment(settings)

    with mlflow.start_run():
        mlflow.log_text("x", "a.txt")

    assert list((tmp_path / "store" / "mlruns").rglob("a.txt"))
    assert not (tmp_path / "mlruns").exists()


def test_set_experiment_rejects_other_artifact_location(
    settings: MLflowSettings, tmp_path: Path
) -> None:
    mlflow.create_experiment("test", artifact_location=str(tmp_path / "elsewhere"))

    with pytest.raises(ValueError, match="MLFLOW_EXPERIMENT_NAME"):
        set_experiment(settings)


def test_set_experiment_leaves_artifacts_to_tracking_server(
    settings: MLflowSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    activated: list[str] = []
    monkeypatch.setattr(cli.mlflow, "set_experiment", activated.append)
    monkeypatch.setattr(cli.mlflow, "create_experiment", pytest.fail)
    server = settings.model_copy(update={"tracking_uri": "http://localhost:5000"})

    set_experiment(server)

    assert activated == ["test"]
