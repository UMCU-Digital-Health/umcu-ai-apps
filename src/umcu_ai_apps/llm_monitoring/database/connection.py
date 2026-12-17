"""Connection to the monitoring database."""

from sqlalchemy.orm import sessionmaker
from umcu_ai_utils.database_connection import get_engine

from umcu_ai_apps.llm_monitoring.database.models import Base, MetricResultRecord


def get_session_factory() -> sessionmaker:
    """Connect to the monitoring database and create the tables if needed.

    The database is chosen by ``DB_ENVIRONMENT`` and the ``DB_*`` variables in the
    environment, so load ``.env`` first.

    Returns
    -------
    sessionmaker
        SQLAlchemy session factory for the monitoring database.
    """
    engine = get_engine(schema_name=MetricResultRecord.__table__.schema)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)
