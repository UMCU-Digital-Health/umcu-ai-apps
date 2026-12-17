"""Command line entry point for the LLM monitoring pipeline."""

import argparse
from pathlib import Path

import mlflow.openai
from dotenv import load_dotenv

from umcu_ai_apps.config import configure_logging
from umcu_ai_apps.llm_monitoring.database.connection import get_session_factory
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo, GeneratedDocumentFiles
from umcu_ai_apps.llm_monitoring.pipeline.pipeline import run_pipeline


def main() -> None:
    """Run the LLM monitoring pipeline on an export."""
    load_dotenv()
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

    mlflow.openai.autolog()

    export = ExportInfo(
        source=GeneratedDocumentFiles(
            dossier_path=args.dossier_path, generated_path=args.generated_path
        ),
        project=args.project,
        model=args.model,
    )
    # No LLM client exists yet, so judge metrics are skipped until one is added.
    run_pipeline(export, get_session_factory(), llm=None)
