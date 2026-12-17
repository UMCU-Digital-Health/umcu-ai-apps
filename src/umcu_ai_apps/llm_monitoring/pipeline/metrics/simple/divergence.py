from collections import Counter
from dataclasses import dataclass
from math import isnan, log, nan

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row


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
    p_total, q_total = sum(p), sum(q)
    if q_total == 0:
        return nan
    p = [count / p_total for count in p]
    q = [count / q_total for count in q]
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

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        score = js_divergence(row[RESPONSE_COLUMN], row[REFERENCE_COLUMN])
        if isnan(score):
            return []
        return [MetricResult("js_divergence", "simple", score)]
