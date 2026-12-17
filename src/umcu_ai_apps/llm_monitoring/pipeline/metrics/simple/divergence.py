from collections import Counter
from dataclasses import dataclass
from math import log, nan

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)


def _kl_divergence(p: list[float], q: list[float]) -> float:
    return sum(pi * log(pi / qi) for pi, qi in zip(p, q, strict=True) if pi > 0)


def js_divergence(summary: str, reference: str) -> float:
    """Jensen-Shannon divergence between the unigram distributions of two texts.

    As in the notebook, the vocabulary is that of the summary, so reference words
    that the summary does not use are ignored. Uses the natural logarithm.

    Parameters
    ----------
    summary : str
        The generated text.
    reference : str
        The reference text.

    Returns
    -------
    float
        The divergence, between 0 and ln(2); lower means more similar. NaN if the
        reference shares no words with the summary.
    """
    summary_counts = Counter(summary.split())
    reference_counts = Counter(reference.split())
    vocabulary = list(summary_counts)
    p = [summary_counts[word] for word in vocabulary]
    q = [reference_counts[word] for word in vocabulary]
    if sum(q) == 0:
        return nan
    p = [count / sum(p) for count in p]
    q = [count / sum(q) for count in q]
    m = [(pi + qi) / 2 for pi, qi in zip(p, q, strict=True)]
    return (_kl_divergence(p, m) + _kl_divergence(q, m)) / 2


@dataclass(frozen=True)
class JsDivergence:
    """Jensen-Shannon divergence between the generated document and the reference.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "js_divergence"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute the JS divergence, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        return {
            "js_divergence": js_divergence(row[RESPONSE_COLUMN], row[REFERENCE_COLUMN])
        }
