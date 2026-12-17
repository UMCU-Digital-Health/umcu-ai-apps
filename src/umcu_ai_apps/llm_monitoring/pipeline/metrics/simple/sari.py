"""SARI, adapted from https://huggingface.co/spaces/evaluate-metric/sari.

The original code is licensed under Apache 2.0.
"""

from collections import Counter
from dataclasses import dataclass

from sacrebleu.tokenizers.tokenizer_13a import Tokenizer13a

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    CONTEXT_COLUMN,
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)

_TOKENIZER = Tokenizer13a()


def _f1(precision: float, recall: float) -> float:
    if precision > 0 or recall > 0:
        return 2 * precision * recall / (precision + recall)
    return 0.0


def _string_ngrams(tokens: list[str], n: int) -> list[str]:
    return [" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]


def sari_ngram(
    source: list[str], candidate: list[str], references: list[list[str]]
) -> tuple[float, float, float]:
    """Compute the keep, deletion and addition scores for one n-gram order.

    Parameters
    ----------
    source : list[str]
        N-grams of the source.
    candidate : list[str]
        N-grams of the generated text.
    references : list[list[str]]
        N-grams of each reference.

    Returns
    -------
    tuple[float, float, float]
        Keep F1, deletion precision and addition F1.
    """
    num_refs = len(references)
    reference_counter = Counter(gram for ref in references for gram in ref)
    source_counter = Counter({g: c * num_refs for g, c in Counter(source).items()})
    candidate_counter = Counter(
        {g: c * num_refs for g, c in Counter(candidate).items()}
    )

    # A score whose denominator is empty is 1, so a perfect match scores highest.
    keep = source_counter & candidate_counter
    keep_good = keep & reference_counter
    keep_all = source_counter & reference_counter
    keep_precision = 1.0
    keep_recall = 1.0
    if keep:
        keep_precision = sum(keep_good[g] / keep[g] for g in keep_good) / len(keep)
    if keep_all:
        keep_recall = sum(keep_good.values()) / sum(keep_all.values())

    deleted = source_counter - candidate_counter
    deleted_good = deleted - reference_counter
    delete_precision = 1.0
    if deleted:
        delete_precision = sum(
            deleted_good[g] / deleted[g] for g in deleted_good
        ) / len(deleted)

    added = set(candidate_counter) - set(source_counter)
    added_good = added & set(reference_counter)
    added_all = set(reference_counter) - set(source_counter)
    add_precision = len(added_good) / len(added) if added else 1.0
    add_recall = len(added_good) / len(added_all) if added_all else 1.0

    return (
        _f1(keep_precision, keep_recall),
        delete_precision,
        _f1(add_precision, add_recall),
    )


def sari_sentence(source: str, candidate: str, references: list[str]) -> float:
    """Compute SARI for one generated text, on 1- to 4-grams.

    Parameters
    ----------
    source : str
        The normalised source text.
    candidate : str
        The normalised generated text.
    references : list[str]
        The normalised references.

    Returns
    -------
    float
        The SARI score, between 0 and 1.
    """
    keep_scores, delete_scores, add_scores = [], [], []
    for n in range(1, 5):
        keep, delete, add = sari_ngram(
            _string_ngrams(source.split(" "), n),
            _string_ngrams(candidate.split(" "), n),
            [_string_ngrams(ref.split(" "), n) for ref in references],
        )
        keep_scores.append(keep)
        delete_scores.append(delete)
        add_scores.append(add)
    return (sum(keep_scores) + sum(delete_scores) + sum(add_scores)) / 12


def normalize(text: str) -> str:
    """Lowercase and tokenize a text with the sacreBLEU 13a tokenizer.

    Parameters
    ----------
    text : str
        The text to normalise.

    Returns
    -------
    str
        The tokens, joined by spaces.
    """
    return _TOKENIZER(text.lower())


@dataclass(frozen=True)
class Sari:
    """SARI: how well the generated document keeps, deletes and adds n-grams.

    Compares the edits from the patient file to the generated document with the
    edits from the patient file to the reference. Scaled to 0-100.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "sari"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute SARI, see ``SimpleMetric.compute``."""
        return score_per_generation(
            data, self.score, (RESPONSE_COLUMN, REFERENCE_COLUMN, CONTEXT_COLUMN)
        )

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        score = sari_sentence(
            normalize(row[CONTEXT_COLUMN]),
            normalize(row[RESPONSE_COLUMN]),
            [normalize(row[REFERENCE_COLUMN])],
        )
        return {"sari": 100 * score}
