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
    """Flesch-Douma reading ease of the generated document; higher is easier.

    The Dutch adaptation of Flesch Reading Ease (Douma, 1960). The notebook used
    the English constants, which score Dutch texts too low because Dutch words
    have more syllables on average.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "readability"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        text = row[RESPONSE_COLUMN]
        words = split_words(text, keep_punctuation=False)
        if not words:
            return []
        syllables = sum(token._.syllables_count or 0 for token in parse(text))
        # The notebook divided the syllables by all tokens, punctuation included;
        # its own formula divides by the number of words.
        score = (
            206.835
            - 0.93 * len(words) / len(split_sentences(text))
            - 77 * syllables / len(words)
        )
        return [MetricResult("readability", "simple", score)]
