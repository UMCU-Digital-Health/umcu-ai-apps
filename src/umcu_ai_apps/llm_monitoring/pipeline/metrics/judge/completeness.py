from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
)


@dataclass(frozen=True)
class Completeness:
    """LLM-judged completeness of the response with respect to the context.

    Attributes
    ----------
    name : str
        Name of the metric.
    prompt_template : str
        Prompt sent to the judge, filled in per evaluated response.
    settings : GenerationSettings
        Settings used when calling the judge LLM.
    """

    name: str = "completeness"
    prompt_template: str = "Context: {context}\nResponse: {response}\n"
    settings: GenerationSettings = GenerationSettings(model="TODO")

    def compute(self, data: ExportData, llm: LLMClient) -> list[MetricResult]:
        """Compute completeness, see ``JudgeMetric.compute``."""
        raise NotImplementedError
