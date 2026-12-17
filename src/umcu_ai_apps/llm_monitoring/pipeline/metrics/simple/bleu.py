from dataclasses import dataclass
from statistics import mean

from sacrebleu.metrics import BLEU

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import split_sentences

_BLEU = BLEU()


@dataclass(frozen=True)
class Bleu:
    """SacreBLEU score and n-gram precisions of the generated document.

    Results: ``bleu`` and ``bleu_precision_1`` to ``bleu_precision_4``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "bleu"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute BLEU, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        result = _BLEU.corpus_score([row[RESPONSE_COLUMN]], [[row[REFERENCE_COLUMN]]])
        scores = {"bleu": result.score}
        for n, precision in enumerate(result.precisions, start=1):
            scores[f"bleu_precision_{n}"] = precision
        return scores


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

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute Self-BLEU, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN,))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        sentences = split_sentences(row[RESPONSE_COLUMN])
        if len(sentences) < 2:
            return {}
        # The notebook returned inside the loop, so it only scored the first
        # sentence; here every sentence is scored, as its description intends.
        scores = [
            _BLEU.corpus_score(
                [sentence],
                [[other] for j, other in enumerate(sentences) if j != i],
            ).score
            for i, sentence in enumerate(sentences)
        ]
        return {"self_bleu": mean(scores)}
