"""SQLAlchemy models for the monitoring database, read by the monitoring dashboard."""

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    MappedAsDataclass,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase, MappedAsDataclass):
    """Base class for all models."""

    pass


class MonitoringRun(Base):
    """Table that stores one run of the monitoring pipeline.

    Attributes
    ----------
    id : int
        Primary key.
    project : str
        Project the run belongs to.
    model : str
        LLM model that generated the evaluated responses (not the judge model).
    mlflow_run_id : str | None
        Id of the MLflow run the results were logged to.
    created_at : datetime
        Timestamp when the run was stored.
    """

    __tablename__ = "monitoring_run"
    __table_args__ = {"schema": "llm_monitoring"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, init=False)
    project: Mapped[str] = mapped_column(String(50), index=True)
    model: Mapped[str] = mapped_column(String(100), index=True)
    mlflow_run_id: Mapped[str | None] = mapped_column(
        String(50), nullable=True, default=None
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default_factory=datetime.now, init=False, index=True
    )

    # Relationships
    metric_results_relation: Mapped[list["MetricResultRecord"]] = relationship(
        back_populates="monitoring_run_relation", init=False
    )


class MetricResultRecord(Base):
    """Table that stores computed metric values.

    Attributes
    ----------
    id : int
        Primary key.
    monitoring_run_id : int
        Foreign key linking to the monitoring run table.
    metric_name : str
        Name of the metric.
    metric_type : str
        Kind of metric: "simple" or "llm_judge".
    value : float
        The computed value.
    department : str | None
        Department the value applies to, or None if it applies to the whole export.
    reference_id : str | None
        Case (one generated document, for now the encounter id) the value applies
        to, or None if it is not computed per case. Filled from the
        ``generation_id`` of the export.
    """

    __tablename__ = "metric_result"
    __table_args__ = {"schema": "llm_monitoring"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, init=False)
    monitoring_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(MonitoringRun.id), index=True, init=False
    )
    metric_name: Mapped[str] = mapped_column(String(100), index=True)
    metric_type: Mapped[str] = mapped_column(String(20))
    value: Mapped[float] = mapped_column(Float)
    department: Mapped[str | None] = mapped_column(
        String(50), index=True, nullable=True, default=None
    )
    reference_id: Mapped[str | None] = mapped_column(
        String(50), index=True, nullable=True, default=None
    )

    # Relationships
    monitoring_run_relation: Mapped["MonitoringRun"] = relationship(
        back_populates="metric_results_relation", init=False
    )
