import string
from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)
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

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute readability, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN,))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        text = row[RESPONSE_COLUMN]
        words = [t for t in split_words(text) if t not in string.punctuation]
        if not words:
            return {}
        syllables = sum(token._.syllables_count or 0 for token in parse(text))
        # The notebook divided the syllables by all tokens, punctuation included;
        # its own formula divides by the number of words.
        score = (
            206.835
            - 1.015 * len(words) / len(split_sentences(text))
            - 84.6 * syllables / len(words)
        )
        return {"readability": score}
