"""Lexical diversity of the generated document on its own."""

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
    ngrams,
    parse,
    split_sentences,
    split_words,
)


def _type_token_ratio(tokens: list[str]) -> float:
    return len(set(tokens)) / len(tokens)


def _mtld_factors(tokens: list[str], threshold: float, min_length: int) -> float:
    # Follows taaled's MTLDER: the last, unfinished factor always counts for the
    # share of the way its type-token ratio has dropped towards the threshold.
    factors = 0.0
    start = 0
    for end in range(1, len(tokens) + 1):
        factor = tokens[start:end]
        if end == len(tokens):
            factors += (1 - _type_token_ratio(factor)) / (1 - threshold)
        elif _type_token_ratio(factor) < threshold and len(factor) >= min_length:
            factors += 1
            start = end
    return factors


def mtld(tokens: list[str], threshold: float = 0.72, min_length: int = 10) -> float:
    """Measure of textual lexical diversity (McCarthy and Jarvis, 2010).

    The original variant (``mtldo`` in taaled): the number of tokens divided by
    the number of factors, averaged over a forward and a backward pass.

    Parameters
    ----------
    tokens : list[str]
        The tokens of the text.
    threshold : float
        Type-token ratio at which a factor ends.
    min_length : int
        Minimum number of tokens in a factor.

    Returns
    -------
    float
        The MTLD; 0 if the text has no factors.
    """
    scores = []
    for direction in (tokens, tokens[::-1]):
        factors = _mtld_factors(direction, threshold, min_length)
        scores.append(len(tokens) / factors if factors else 0.0)
    return sum(scores) / 2


def distinct_n(text: str, n: int) -> float:
    """Number of distinct n-grams divided by the number of tokens (Li et al., 2016).

    N-grams do not cross sentence boundaries.

    Parameters
    ----------
    text : str
        The text.
    n : int
        The n-gram size.

    Returns
    -------
    float
        The distinct-n score.
    """
    unique: set[tuple[str, ...]] = set()
    num_tokens = 0
    for sentence in split_sentences(text):
        tokens = split_words(sentence)
        unique.update(ngrams(tokens, n))
        num_tokens += len(tokens)
    # The notebook divided by the tokens of the last sentence only; its
    # description says the total number of generated tokens.
    return len(unique) / num_tokens


@dataclass(frozen=True)
class Mtld:
    """MTLD of the generated document, on lemma and part-of-speech pairs.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "mtld"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute MTLD, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN,))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        tokens = [
            f"{token.lemma_}_{token.pos_}"
            for token in parse(row[RESPONSE_COLUMN])
            if token.pos_ not in ("PUNCT", "SPACE")
        ]
        if not tokens:
            return {}
        return {"mtld": mtld(tokens)}


@dataclass(frozen=True)
class DistinctN:
    """Distinct-1, -2 and -3 of the generated document.

    Results: ``distinct_1``, ``distinct_2`` and ``distinct_3``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "distinct_n"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute distinct-n, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN,))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        return {f"distinct_{n}": distinct_n(row[RESPONSE_COLUMN], n) for n in (1, 2, 3)}
