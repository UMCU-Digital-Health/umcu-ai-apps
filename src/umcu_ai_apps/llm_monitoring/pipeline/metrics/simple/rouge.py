from dataclasses import dataclass
from itertools import combinations
from statistics import mean

from rouge_metric import PyRouge

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (
    lemmatize,
    split_sentences,
)

_ROUGE = PyRouge(
    rouge_n=(1, 2),
    rouge_l=True,
    rouge_w=True,
    rouge_w_weight=1.2,
    rouge_s=True,
    rouge_su=True,
    skip_gap=4,
)
_ROUGE_RESULT_NAMES = {
    "rouge-1": "rouge_1",
    "rouge-2": "rouge_2",
    "rouge-l": "rouge_l",
    "rouge-w-1.2": "rouge_w_1_2",
    "rouge-s4": "rouge_s4",
    "rouge-su4": "rouge_su4",
}
_REDUNDANCY_ROUGE = PyRouge(rouge_n=(1, 2), rouge_l=True)


@dataclass(frozen=True)
class Rouge:
    """ROUGE F-scores between the generated document and the reference.

    Both texts are lemmatized, without stopwords and punctuation, first.
    Results: ``rouge_1``, ``rouge_2``, ``rouge_l``, ``rouge_w_1_2``, ``rouge_s4``
    and ``rouge_su4``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "rouge"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute ROUGE, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        scores = _ROUGE.evaluate(
            [lemmatize(row[RESPONSE_COLUMN])], [[lemmatize(row[REFERENCE_COLUMN])]]
        )
        return {
            result_name: scores[rouge_name]["f"]
            for rouge_name, result_name in _ROUGE_RESULT_NAMES.items()
        }


@dataclass(frozen=True)
class Redundancy:
    """Mean ROUGE F-score between all sentence pairs of the generated document.

    A high score means sentences repeat each other; a single sentence scores 0.
    Results: ``redundancy_rouge_1``, ``redundancy_rouge_2`` and
    ``redundancy_rouge_l``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "redundancy"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute redundancy, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN,))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        # The notebook used rouge-score, whose tokenizer drops characters such as
        # "ë"; lowercasing with rouge-metric keeps Dutch words intact.
        sentences = [s.lower() for s in split_sentences(row[RESPONSE_COLUMN])]
        names = {"rouge-1": "1", "rouge-2": "2", "rouge-l": "l"}
        pair_scores: dict[str, list[float]] = {name: [] for name in names}
        for first, second in combinations(sentences, 2):
            scores = _REDUNDANCY_ROUGE.evaluate([first], [[second]])
            for name in names:
                pair_scores[name].append(scores[name]["f"])
        return {
            f"redundancy_rouge_{suffix}": mean(pair_scores[name])
            if pair_scores[name]
            else 0.0
            for name, suffix in names.items()
        }
