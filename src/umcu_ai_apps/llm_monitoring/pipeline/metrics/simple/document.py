"""Checks on the generated document on its own."""

from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (
    PLACEHOLDER_PATTERN,
    split_words,
)


@dataclass(frozen=True)
class ResponseLength:
    """Number of words in the generated document, without punctuation.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "response_length"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        words = split_words(row[RESPONSE_COLUMN], keep_punctuation=False)
        return [MetricResult("response_length", "simple", len(words))]


@dataclass(frozen=True)
class Placeholders:
    """Number of anonymisation placeholders, such as ``[PERSOON-1]``, in the document.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "placeholders"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        count = len(PLACEHOLDER_PATTERN.findall(row[RESPONSE_COLUMN]))
        return [MetricResult("placeholders", "simple", count)]
