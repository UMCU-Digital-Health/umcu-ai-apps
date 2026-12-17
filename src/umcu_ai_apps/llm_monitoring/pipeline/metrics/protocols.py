"""Protocols and data classes that define what a metric is.

A simple metric is any class with a matching ``name`` and ``compute``; its attributes
are read-only properties in the protocol, so frozen dataclasses match. A judge metric
is a ``JudgeMetric`` with its own prompt and answer parser.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from umcu_ai_apps.llm_monitoring.pipeline.data import CONTEXT_COLUMN, RESPONSE_COLUMN

type Row = dict[str, Any]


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
    max_tokens : int | None
        Maximum number of tokens to generate.
    system_prompt : str | None
        Optional system prompt.
    """

    model: str
    max_tokens: int | None = None
    system_prompt: str | None = None


class LLMClient(Protocol):
    """Connection to an LLM, shared by all judge metrics."""

    async def complete(self, prompt: str, settings: GenerationSettings) -> str:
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
    """A metric that is computed from the texts of one generation, e.g. ROUGE.

    The pipeline loops over the generations of the export and computes each one.
    """

    @property
    def name(self) -> str:
        """Name of the metric."""
        ...

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation.

        Parameters
        ----------
        row : Row
            The generation, by column name.

        Returns
        -------
        list[MetricResult]
            The computed values, e.g. ``rouge_1`` and ``rouge_2``. A value that
            is undefined for the generation is left out. The pipeline fills in
            ``generation_id`` and ``department``.
        """
        ...


@dataclass(frozen=True)
class JudgeMetric:
    """A metric that lets an LLM judge the texts of one generation.

    The pipeline judges all generations of the export concurrently, as the judge
    calls wait on the LLM. ``prompt_template`` and ``settings`` are logged to MLflow:
    changing the prompt changes the metric.

    Attributes
    ----------
    name : str
        Name of the metric and of its result.
    prompt_template : str
        Prompt sent to the judge, in which ``{original_text}`` and
        ``{generated_summary}`` are filled in per generation.
    settings : GenerationSettings
        Settings used when calling the judge LLM.
    parse : Callable[[str], float | None]
        Turns the answer of the judge into the metric value, or None if it cannot.
    """

    name: str
    prompt_template: str
    settings: GenerationSettings
    parse: Callable[[str], float | None]

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        """Let the LLM judge one generation.

        Parameters
        ----------
        row : Row
            The generation, by column name.
        llm : LLMClient
            Connection to the LLM that acts as judge.

        Returns
        -------
        list[MetricResult]
            The judged value. The pipeline fills in ``generation_id`` and
            ``department``.

        Raises
        ------
        ValueError
            If the answer of the judge cannot be turned into a value.
        """
        prompt = self.prompt_template.format(
            original_text=row[CONTEXT_COLUMN], generated_summary=row[RESPONSE_COLUMN]
        )
        value = self.parse(await llm.complete(prompt, self.settings))
        # The answer itself is not in the message, as it may contain patient data.
        if value is None:
            raise ValueError(f"Could not parse the {self.name} judgement.")
        return [MetricResult(self.name, "llm_judge", value)]
