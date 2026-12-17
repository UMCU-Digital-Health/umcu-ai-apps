import string
from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (
    parse,
    split_sentences,
    split_words,
)


@dataclass(frozen=True)
class Readability:
    """Flesch Reading Ease of the generated document; higher is easier.

    Uses the original English constants, as in the notebook, so the scores are
    comparable between documents but not to Dutch readability scales.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "readability"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        text = row[RESPONSE_COLUMN]
        words = [t for t in split_words(text) if t not in string.punctuation]
        if not words:
            return []
        syllables = sum(token._.syllables_count or 0 for token in parse(text))
        # The notebook divided the syllables by all tokens, punctuation included;
        # its own formula divides by the number of words.
        score = (
            206.835
            - 1.015 * len(words) / len(split_sentences(text))
            - 84.6 * syllables / len(words)
        )
        return [MetricResult("readability", "simple", score)]
