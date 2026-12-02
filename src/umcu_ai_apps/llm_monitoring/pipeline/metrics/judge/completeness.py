from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
)


class Completeness:
    """LLM-judged completeness of the response with respect to the context."""

    name = "completeness"
    prompt_template = "Context: {context}\nResponse: {response}\n"
    settings = GenerationSettings(model="TODO")

    def compute(self, data: ExportData, llm: LLMClient) -> list[MetricResult]:
        """Compute completeness, see ``JudgeMetric.compute``."""
        raise NotImplementedError
