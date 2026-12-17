"""HTTP entry point for the LLM monitoring pipeline.

Start locally with::

    uv run --extra llm-monitoring uvicorn umcu_ai_apps.llm_monitoring.pipeline.api:app
"""

from functools import cache
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import sessionmaker

from umcu_ai_apps.config import configure_logging
from umcu_ai_apps.llm_monitoring.database.connection import get_session_factory
from umcu_ai_apps.llm_monitoring.pipeline.data import ExportInfo
from umcu_ai_apps.llm_monitoring.pipeline.llm_client import get_llm_client
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import LLMClient
from umcu_ai_apps.llm_monitoring.pipeline.pipeline import run_pipeline

configure_logging()

app = FastAPI(title="LLM monitoring pipeline")


class Generation(BaseModel):
    """One generated text to compute the metrics on.

    Attributes
    ----------
    generation_id : str
        Unique identifier of the generation.
    context : str
        The input the response was generated from.
    response : str
        The generated text.
    reference : str | None
        A reference text written by a human to compare the response to.
    department : str | None
        Department the generation belongs to.
    """

    generation_id: str
    context: str
    response: str
    reference: str | None = None
    department: str | None = None


class RunRequest(BaseModel):
    """A set of generations that is stored as one monitoring run.

    Attributes
    ----------
    project : str
        Project the generations belong to.
    model : str
        LLM model that generated the responses (not the judge model).
    generations : list[Generation]
        The generations to compute the metrics on.
    """

    project: str
    model: str
    generations: list[Generation] = Field(min_length=1)


class RunResponse(BaseModel):
    """Result of a monitoring run.

    Attributes
    ----------
    monitoring_run_id : int
        Id of the stored monitoring run.
    """

    monitoring_run_id: int


# Cached because it creates the tables; the LLM client is not cached, as its
# async HTTP client is bound to the event loop of the request that created it.
_session_factory = cache(get_session_factory)


# A sync endpoint, because FastAPI runs it in a worker thread without an event
# loop, where run_pipeline can start its own for the judge metrics.
@app.post("/runs")
def create_run(
    request: RunRequest,
    session_factory: Annotated[sessionmaker, Depends(_session_factory)],
    llm: Annotated[LLMClient | None, Depends(get_llm_client)],
) -> RunResponse:
    """Compute all metrics on the generations and store them in the database.

    Unlike the CLI, the results are not logged to MLflow.

    Parameters
    ----------
    request : RunRequest
        The generations, with their project and model.
    session_factory : sessionmaker
        SQLAlchemy session factory for the monitoring database.
    llm : LLMClient | None
        Connection to the LLM used by judge metrics, or None to skip them.

    Returns
    -------
    RunResponse
        Id of the stored monitoring run.

    Raises
    ------
    HTTPException
        422 if the generations do not meet the export data contract, e.g. empty
        texts or duplicate generation ids.
    """
    export = ExportInfo(
        source=pd.DataFrame([g.model_dump() for g in request.generations]),
        project=request.project,
        model=request.model,
    )
    try:
        run_id = run_pipeline(export, session_factory, llm, log_to_mlflow=False)
    except ValueError as error:
        # Metric failures are caught inside run_pipeline, so a ValueError here
        # comes from validating the export data.
        raise HTTPException(status_code=422, detail=str(error)) from error
    return RunResponse(monitoring_run_id=run_id)
