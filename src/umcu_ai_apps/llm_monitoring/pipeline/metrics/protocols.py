"""Protocols and data classes that define what a metric is.

Metrics do not inherit from anything: any class with a matching ``name`` and
``compute`` (and for judge metrics ``prompt_template`` and ``settings``) is a metric.
Attributes are read-only properties in the protocols, so frozen dataclasses match.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData


@dataclass
class MetricResult:
    """A single computed metric value.

    Attributes
    ----------
    metric_name : str
        Name of the metric that produced the value.
    metric_type : Literal["simple", "llm_judge"]
        Kind of metric, used to report both kinds separately.
    value : float
        The computed value.
    department : str | None
        Department the value applies to, or None if it applies to the whole export.
    generation_id : str | None
        Generation (row of the export) the value applies to, or None if it is not
        computed per generation.
    """

    metric_name: str
    metric_type: Literal["simple", "llm_judge"]
    value: float
    department: str | None = None
    generation_id: str | None = None


@dataclass(frozen=True)
class GenerationSettings:
    """Settings a judge metric uses when calling the LLM.

    Attributes
    ----------
    model : str
        Name of the model to use.
    temperature : float
        Sampling temperature.
    max_tokens : int | None
        Maximum number of tokens to generate.
    system_prompt : str | None
        Optional system prompt.
    """

    model: str
    temperature: float = 0.0
    max_tokens: int | None = None
    system_prompt: str | None = None


class LLMClient(Protocol):
    """Connection to an LLM, shared by all judge metrics."""

    def complete(self, prompt: str, settings: GenerationSettings) -> str:
        """Send a prompt to the LLM and return its answer.

        Parameters
        ----------
        prompt : str
            The prompt to send.
        settings : GenerationSettings
            Generation settings, owned by the calling metric.

        Returns
        -------
        str
            The answer of the LLM.
        """
        ...


class SimpleMetric(Protocol):
    """A metric that is computed from the export data alone, e.g. ROUGE."""

    @property
    def name(self) -> str:
        """Name of the metric."""
        ...

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute the metric.

        Parameters
        ----------
        data : ExportData
            The export data.

        Returns
        -------
        list[MetricResult]
            The computed values.
        """
        ...


class JudgeMetric(Protocol):
    """A metric that uses an LLM as a judge.

    ``prompt_template`` and ``settings`` are part of the protocol so the pipeline
    can log them to MLflow: changing the prompt changes the metric.
    """

    @property
    def name(self) -> str:
        """Name of the metric."""
        ...

    @property
    def prompt_template(self) -> str:
        """Prompt sent to the judge."""
        ...

    @property
    def settings(self) -> GenerationSettings:
        """Settings used when calling the judge LLM."""
        ...

    def compute(self, data: ExportData, llm: LLMClient) -> list[MetricResult]:
        """Compute the metric.

        Parameters
        ----------
        data : ExportData
            The export data.
        llm : LLMClient
            Connection to the LLM that acts as judge.

        Returns
        -------
        list[MetricResult]
            The computed values.
        """
        ...
