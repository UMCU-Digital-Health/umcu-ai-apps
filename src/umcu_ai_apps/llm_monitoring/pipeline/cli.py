"""Command line entry point for the LLM monitoring pipeline."""

import argparse
from pathlib import Path

import mlflow.openai
from dotenv import load_dotenv

from umcu_ai_apps.config import configure_logging
from umcu_ai_apps.llm_monitoring.database.connection import get_session_factory
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.pipeline import run_pipeline


def main() -> None:
    """Run the LLM monitoring pipeline on an export file."""
    load_dotenv()
    configure_logging()

    parser = argparse.ArgumentParser(
        description="Compute monitoring metrics on an export file.",
    )
    parser.add_argument("path", type=Path, help="Path to the export file.")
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

    export = ExportInfo(path=args.path, project=args.project, model=args.model)
    # No LLM client exists yet, so judge metrics are skipped until one is added.
    run_pipeline(export, get_session_factory(), llm=None)
