"""Machine translation metrics that compare the generated document to the reference."""

from dataclasses import dataclass

from nltk.translate.meteor_score import single_meteor_score
from nltk.translate.nist_score import sentence_nist
from sacrebleu.metrics import CHRF

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import split_words

_CHRF_PLUS = CHRF(word_order=1)
_CHRF_PLUS_PLUS = CHRF(word_order=2)


@dataclass(frozen=True)
class Meteor:
    """METEOR score of the generated document against the reference.

    Synonym matching uses the English WordNet, as in the notebook, so for Dutch
    the score mostly reflects exact and stemmed word matches.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "meteor"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        score = single_meteor_score(
            split_words(row[REFERENCE_COLUMN]),
            split_words(row[RESPONSE_COLUMN]),
            alpha=0.9,
            beta=3.0,
            gamma=0.5,
        )
        return [MetricResult("meteor", "simple", score)]


@dataclass(frozen=True)
class Nist:
    """NIST score of the generated document against the reference.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "nist"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        score = sentence_nist(
            [split_words(row[REFERENCE_COLUMN])], split_words(row[RESPONSE_COLUMN])
        )
        return [MetricResult("nist", "simple", score)]


@dataclass(frozen=True)
class Chrf:
    """Character n-gram F-score with word unigrams (chrF+) and bigrams (chrF++).

    Results: ``chrf_plus`` and ``chrf_plus_plus``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "chrf"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        hypotheses = [row[RESPONSE_COLUMN]]
        references = [[row[REFERENCE_COLUMN]]]
        values = {
            "chrf_plus": _CHRF_PLUS.corpus_score(hypotheses, references).score,
            "chrf_plus_plus": _CHRF_PLUS_PLUS.corpus_score(
                hypotheses, references
            ).score,
        }
        return [MetricResult(name, "simple", value) for name, value in values.items()]
