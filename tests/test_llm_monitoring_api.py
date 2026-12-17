import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.llm_monitoring.pipeline import api
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo, load_export


def request(**generation) -> api.RunRequest:
    return api.RunRequest(
        project="p",
        model="m",
        generations=[{"generation_id": "1", "context": "c", "response": "r"}]
        + ([generation] if generation else []),
    )


def test_create_run_runs_pipeline_without_mlflow(monkeypatch):
    calls = []

    def run_pipeline(export: ExportInfo, factory, llm, log_to_mlflow):
        calls.append((load_export(export), export.project, llm, log_to_mlflow))
        return 3

    monkeypatch.setattr(api, "run_pipeline", run_pipeline)

    response = api.create_run(request(), sessionmaker(), None)

    assert response.monitoring_run_id == 3
    [(data, project, llm, log_to_mlflow)] = calls
    assert data["generation_id"].tolist() == ["1"]
    assert (project, llm, log_to_mlflow) == ("p", None, False)


def test_create_run_rejects_invalid_export_data(monkeypatch):
    monkeypatch.setattr(
        api, "run_pipeline", lambda export, *args, **kwargs: load_export(export)
    )
    duplicate = request(generation_id="1", context="c", response="r")

    with pytest.raises(HTTPException) as error:
        api.create_run(duplicate, sessionmaker(), None)

    assert error.value.status_code == 422


def test_run_request_needs_generations():
    with pytest.raises(ValidationError):
        api.RunRequest(project="p", model="m", generations=[])
