"""Machine translation metrics that compare the generated document to the reference."""

from dataclasses import dataclass

from nltk.translate.meteor_score import single_meteor_score
from nltk.translate.nist_score import sentence_nist
from sacrebleu.metrics import CHRF

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)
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

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute METEOR, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        score = single_meteor_score(
            split_words(row[REFERENCE_COLUMN]),
            split_words(row[RESPONSE_COLUMN]),
            alpha=0.9,
            beta=3.0,
            gamma=0.5,
        )
        return {"meteor": score}


@dataclass(frozen=True)
class Nist:
    """NIST score of the generated document against the reference.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "nist"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute NIST, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        score = sentence_nist(
            [split_words(row[REFERENCE_COLUMN])], split_words(row[RESPONSE_COLUMN])
        )
        return {"nist": score}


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

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute chrF, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        hypotheses = [row[RESPONSE_COLUMN]]
        references = [[row[REFERENCE_COLUMN]]]
        return {
            "chrf_plus": _CHRF_PLUS.corpus_score(hypotheses, references).score,
            "chrf_plus_plus": _CHRF_PLUS_PLUS.corpus_score(
                hypotheses, references
            ).score,
        }
