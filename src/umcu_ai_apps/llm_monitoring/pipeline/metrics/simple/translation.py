"""Machine translation metric that compares the generated document to the reference."""

from dataclasses import dataclass

from sacrebleu.metrics import CHRF

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row

_CHRF_PLUS_PLUS = CHRF(word_order=2)


@dataclass(frozen=True)
class Chrf:
    """Character n-gram F-score with word unigrams and bigrams (chrF++).

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "chrf"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        if not row.get(REFERENCE_COLUMN):
            return []
        result = _CHRF_PLUS_PLUS.corpus_score(
            [row[RESPONSE_COLUMN]], [[row[REFERENCE_COLUMN]]]
        )
        return [MetricResult("chrf_plus_plus", "simple", result.score)]
