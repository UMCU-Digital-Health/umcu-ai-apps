from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult


@dataclass(frozen=True)
class Rouge:
    """ROUGE-L overlap between the LLM response and a reference text.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "rouge_l"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute ROUGE-L, see ``SimpleMetric.compute``."""
        raise NotImplementedError
