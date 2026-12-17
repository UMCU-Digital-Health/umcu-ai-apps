"""Connection to the monitoring database, shared by the pipeline and the dashboard."""

import logging
import os
from typing import Literal, cast

from dotenv import load_dotenv
from sqlalchemy.orm import sessionmaker
from umcu_ai_utils.database_connection import get_engine

from umcu_ai_apps.llm_monitoring.database.models import Base, MetricResultRecord

logger = logging.getLogger(__name__)


def get_session_factory(
    db_env: Literal["PROD", "ACC", "DEBUG"] | None = None,
) -> sessionmaker:
    """Connect to the monitoring database and create the tables if needed.

    Parameters
    ----------
    db_env : {"PROD", "ACC", "DEBUG"} | None
        Database environment to connect to. When None, it is read from
        ``DB_ENVIRONMENT``.

    Returns
    -------
    sessionmaker
        SQLAlchemy session factory for the monitoring database.
    """
    load_dotenv()
    if db_env is None:
        db_env = cast(Literal["PROD", "ACC", "DEBUG"], os.getenv("DB_ENVIRONMENT"))
    engine = get_engine(
        db_env=db_env,
        schema_name=MetricResultRecord.__table__.schema,
    )
    logger.info(f"Using database environment: {db_env}")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)
