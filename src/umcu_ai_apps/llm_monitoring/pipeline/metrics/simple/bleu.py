from dataclasses import dataclass
from statistics import mean

from sacrebleu.metrics import BLEU

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import split_sentences

_BLEU = BLEU()


@dataclass(frozen=True)
class Bleu:
    """SacreBLEU score of the generated document against the reference.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "bleu"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        if not row.get(REFERENCE_COLUMN):
            return []
        result = _BLEU.corpus_score([row[RESPONSE_COLUMN]], [[row[REFERENCE_COLUMN]]])
        return [MetricResult("bleu", "simple", result.score)]


@dataclass(frozen=True)
class SelfBleu:
    """Mean BLEU of each sentence against the other sentences of the document.

    A high score means the document repeats itself. Documents with fewer than two
    sentences are skipped.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "self_bleu"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        sentences = split_sentences(row[RESPONSE_COLUMN])
        if len(sentences) < 2:
            return []
        # The notebook returned inside the loop, so it only scored the first
        # sentence; here every sentence is scored, as its description intends.
        scores = [
            _BLEU.corpus_score(
                [sentence],
                [[other] for j, other in enumerate(sentences) if j != i],
            ).score
            for i, sentence in enumerate(sentences)
        ]
        return [MetricResult("self_bleu", "simple", mean(scores))]
