from dataclasses import dataclass

from rouge_metric import PyRouge

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import lemmatize

_ROUGE = PyRouge(rouge_n=(1, 2), rouge_l=True)
_ROUGE_RESULT_NAMES = {"rouge-1": "rouge_1", "rouge-2": "rouge_2", "rouge-l": "rouge_l"}


@dataclass(frozen=True)
class Rouge:
    """ROUGE F-scores between the generated document and the reference.

    Both texts are lemmatized, without stopwords and punctuation, first.
    Results: ``rouge_1``, ``rouge_2`` and ``rouge_l``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "rouge"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        if not row.get(REFERENCE_COLUMN):
            return []
        scores = _ROUGE.evaluate(
            [lemmatize(row[RESPONSE_COLUMN])], [[lemmatize(row[REFERENCE_COLUMN])]]
        )
        return [
            MetricResult(result_name, "simple", scores[rouge_name]["f"])
            for rouge_name, result_name in _ROUGE_RESULT_NAMES.items()
        ]
