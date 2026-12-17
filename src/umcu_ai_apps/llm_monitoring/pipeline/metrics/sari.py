"""SARI, adapted from https://huggingface.co/spaces/evaluate-metric/sari.

The original code is licensed under Apache 2.0.
"""

from collections import Counter

from sacrebleu.tokenizers.tokenizer_13a import Tokenizer13a

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    CONTEXT_COLUMN,
    REFERENCE_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.text import ngrams

_TOKENIZER = Tokenizer13a()


def _f1(precision: float, recall: float) -> float:
    if precision > 0 or recall > 0:
        return 2 * precision * recall / (precision + recall)
    return 0.0


def sari_ngram(
    source: list[tuple[str, ...]],
    candidate: list[tuple[str, ...]],
    reference: list[tuple[str, ...]],
) -> tuple[float, float, float]:
    """Compute the keep, deletion and addition scores for one n-gram order.

    The original supports several references; the pipeline always has one.

    Parameters
    ----------
    source : list[tuple[str, ...]]
        N-grams of the source.
    candidate : list[tuple[str, ...]]
        N-grams of the generated text.
    reference : list[tuple[str, ...]]
        N-grams of the reference.

    Returns
    -------
    tuple[float, float, float]
        Keep F1, deletion precision and addition F1.
    """
    source_counter = Counter(source)
    candidate_counter = Counter(candidate)
    reference_counter = Counter(reference)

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


def sari_sentence(source: str, candidate: str, reference: str) -> float:
    """Compute SARI for one generated text, on 1- to 4-grams.

    Parameters
    ----------
    source : str
        The normalised source text.
    candidate : str
        The normalised generated text.
    reference : str
        The normalised reference.

    Returns
    -------
    float
        The SARI score, between 0 and 1.
    """
    tokens = [text.split(" ") for text in (source, candidate, reference)]
    keep, delete, add = zip(
        *(sari_ngram(*(ngrams(t, n) for t in tokens)) for n in range(1, 5)),
        strict=True,
    )
    return (sum(keep) + sum(delete) + sum(add)) / 12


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


def sari(row: Row) -> dict[str, float]:
    """SARI: how well the generated document keeps, deletes and adds n-grams.

    Compares the edits from the patient file to the generated document with the
    edits from the patient file to the reference. Scaled to 0-100. Generations
    without a reference get no value.
    """
    if not row.get(REFERENCE_COLUMN):
        return {}
    score = sari_sentence(
        normalize(row[CONTEXT_COLUMN]),
        normalize(row[RESPONSE_COLUMN]),
        normalize(row[REFERENCE_COLUMN]),
    )
    return {"sari": 100 * score}
