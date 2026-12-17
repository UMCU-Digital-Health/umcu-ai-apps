"""Command line entry point for the LLM monitoring pipeline."""

import argparse
from pathlib import Path

import mlflow
import mlflow.openai
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

from umcu_ai_apps.config import configure_logging
from umcu_ai_apps.llm_monitoring.database.connection import get_session_factory
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo, GeneratedDocumentFiles
from umcu_ai_apps.llm_monitoring.pipeline.llm_client import get_llm_client
from umcu_ai_apps.llm_monitoring.pipeline.pipeline import run_pipeline
from umcu_ai_apps.llm_monitoring.settings import MLflowSettings


def set_experiment(settings: MLflowSettings) -> None:
    """Make the configured experiment active, creating it if it does not exist.

    With a SQLite tracking URI the experiment stores its artifacts and traces in the
    folder ``mlruns`` next to the database file. MLflow's default is ``./mlruns`` in
    the working directory, which would put traces with patient data in the
    repository.

    Parameters
    ----------
    settings : MLflowSettings
        MLflow configuration of the pipeline.

    Raises
    ------
    ValueError
        If the experiment exists with another artifact location; MLflow cannot
        move it, so the artifacts would end up in the wrong folder.
    """
    database = (
        make_url(settings.tracking_uri).database
        if settings.tracking_uri.startswith("sqlite")
        else None
    )
    if not database:
        # A tracking server chooses the artifact location itself.
        mlflow.set_experiment(settings.experiment_name)
        return
    location = str(Path(database).expanduser().resolve().parent / "mlruns")
    experiment = mlflow.get_experiment_by_name(settings.experiment_name)
    if experiment is None:
        mlflow.create_experiment(settings.experiment_name, artifact_location=location)
    elif experiment.artifact_location != location:
        raise ValueError(
            f"MLflow experiment {settings.experiment_name!r} stores its artifacts in "
            f"{experiment.artifact_location}, not next to the database in "
            f"{location}. Set MLFLOW_EXPERIMENT_NAME to a new experiment."
        )
    mlflow.set_experiment(settings.experiment_name)


def main() -> None:
    """Run the LLM monitoring pipeline on an export file."""
    configure_logging()

    parser = argparse.ArgumentParser(
        description="Compute monitoring metrics on an export.",
    )
    parser.add_argument(
        "dossier_path",
        type=Path,
        help="Parquet file with the patient record notes, including the reference "
        "document.",
    )
    parser.add_argument(
        "generated_path", type=Path, help="Parquet file with the generated documents."
    )
    parser.add_argument(
        "--project",
        "-p",
        required=True,
        help="Project the export belongs to.",
    )
    parser.add_argument(
        "--model",
        "-m",
        required=True,
        help="LLM model that generated the evaluated responses (not the judge model).",
    )
    args = parser.parse_args()
    # umcu_ai_utils reads the database settings from the environment, not from .env.
    load_dotenv(".env")

    mlflow_settings = MLflowSettings()
    mlflow.set_tracking_uri(mlflow_settings.tracking_uri)
    set_experiment(mlflow_settings)
    mlflow.openai.autolog()

    export = ExportInfo(
        source=GeneratedDocumentFiles(
            dossier_path=args.dossier_path, generated_path=args.generated_path
        ),
        project=args.project,
        model=args.model,
    )
    run_pipeline(export, get_session_factory(), llm=get_llm_client())
