"""Metrics that compare the generated document to the patient file it summarises."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from rake_nltk import Rake

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (
    CONTEXT_COLUMN,
    RESPONSE_COLUMN,
    Row,
    Scores,
    score_per_generation,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (
    ensure_nltk_data,
    get_nlp,
    ngrams,
    split_words,
)


def extractive_fragments(summary: Sequence[str], text: Sequence[str]) -> list[int]:
    """Find the lengths of the extractive fragments of a summary in a text.

    Greedy matching from Grusky et al. (2018): from each summary position, take
    the longest token sequence that also occurs in the text.

    Parameters
    ----------
    summary : Sequence[str]
        Tokens of the summary.
    text : Sequence[str]
        Tokens of the text.

    Returns
    -------
    list[int]
        Length of each fragment, in summary order.
    """
    lengths: list[int] = []
    i = 0
    while i < len(summary):
        best = 0
        j = 0
        while j < len(text):
            if summary[i] != text[j]:
                j += 1
                continue
            length = 0
            while (
                i + length < len(summary)
                and j + length < len(text)
                and summary[i + length] == text[j + length]
            ):
                length += 1
            best = max(best, length)
            j += length
        if best > 0:
            lengths.append(best)
            i += best
        else:
            i += 1
    return lengths


@dataclass(frozen=True)
class Fragments:
    """Extractiveness of the generated document (Grusky et al., 2018).

    Results:

    - ``coverage``: share of summary tokens that are part of a copied fragment.
    - ``density``: mean squared fragment length per summary token.
    - ``compression``: source length divided by summary length.
    - ``abstractivity``: ``1 - density / summary length`` (Koh et al., 2022).

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "fragments"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute fragment metrics, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN, CONTEXT_COLUMN))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        tokenizer = get_nlp().tokenizer
        summary = [token.text.lower() for token in tokenizer(row[RESPONSE_COLUMN])]
        text = [token.text.lower() for token in tokenizer(row[CONTEXT_COLUMN])]
        lengths = extractive_fragments(summary, text)
        density = sum(length**2 for length in lengths) / len(summary)
        return {
            "coverage": sum(lengths) / len(summary),
            "density": density,
            "compression": len(text) / len(summary),
            "abstractivity": 1 - density / len(summary),
        }


@dataclass(frozen=True)
class NovelNgrams:
    """Percentage of distinct n-grams in the generated document not in the source.

    Degree of abstraction from Tang et al. (2023). Results: ``novel_1gram`` and
    ``novel_2gram``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "novel_ngrams"

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute novel n-gram percentages, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN, CONTEXT_COLUMN))

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        summary = row[RESPONSE_COLUMN].lower().split()
        source = row[CONTEXT_COLUMN].lower().split()
        scores: Scores = {}
        for n in (1, 2):
            summary_ngrams = set(ngrams(summary, n))
            if summary_ngrams:
                novel = summary_ngrams - set(ngrams(source, n))
                scores[f"novel_{n}gram"] = len(novel) / len(summary_ngrams) * 100
        return scores


@dataclass(frozen=True)
class Uniformity:
    """How evenly the keywords of the generated document spread over the source.

    Normalised entropy of the decile positions in the source of the top keywords
    of the generated document (Koh et al., 2022): close to 1 means the content
    comes from the whole patient file, close to 0 means it comes from one part.
    Documents whose keywords do not occur in the source are skipped.

    Attributes
    ----------
    name : str
        Name of the metric.
    top_n : int
        Number of keywords to use.
    """

    name: str = "uniformity"
    top_n: int = 20

    def compute(self, data: ExportData) -> list[MetricResult]:
        """Compute uniformity, see ``SimpleMetric.compute``."""
        return score_per_generation(data, self.score, (RESPONSE_COLUMN, CONTEXT_COLUMN))

    def keywords(self, text: str) -> set[str]:
        """Extract the most frequent words of the RAKE key phrases of a text.

        Parameters
        ----------
        text : str
            The text to extract keywords from.

        Returns
        -------
        set[str]
            The ``top_n`` keywords, lowercased.
        """
        ensure_nltk_data()
        rake = Rake(language="dutch")
        rake.extract_keywords_from_text(text)
        words = Counter(
            word for phrase in rake.get_ranked_phrases() for word in phrase.split()
        )
        return {word for word, _ in words.most_common(self.top_n)}

    def score(self, row: Row) -> Scores:
        """Score one row, see ``score_per_generation``."""
        keywords = self.keywords(row[RESPONSE_COLUMN])
        source = split_words(row[CONTEXT_COLUMN].lower())
        deciles = [
            min(int(position / len(source) * 10), 9)
            for position, word in enumerate(source)
            if word in keywords
        ]
        if not deciles:
            return {}
        counts = Counter(deciles).values()
        entropy = -sum(c / len(deciles) * math.log(c / len(deciles)) for c in counts)
        return {"uniformity": entropy / math.log(10)}
