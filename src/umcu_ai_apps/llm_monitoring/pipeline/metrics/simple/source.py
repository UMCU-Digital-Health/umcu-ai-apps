"""Metrics that compare the generated document to the patient file it summarises."""

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from spacy.lang.nl.stop_words import STOP_WORDS

from umcu_ai_apps.llm_monitoring.pipeline.data import (
    CONTEXT_COLUMN,
    RESPONSE_COLUMN,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import MetricResult, Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (
    PLACEHOLDER_PATTERN,
    get_nlp,
    ngrams,
    split_words,
)

_DAY_FIRST_DATE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b")
_YEAR_FIRST_DATE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def extract_numbers(text: str) -> set[str]:
    """Extract the dates and numbers of a text in a normalised form.

    Dates in day-month-year and year-month-day order become ``yyyy-mm-dd``, so
    "07-05-2025" in a letter matches the note date "2025-05-07" in the record.
    Other numbers are compared by value, so "2,5" matches "2.5" and "05" matches
    "5"; a range such as "0-60" gives the numbers 0 and 60. The digits of
    anonymisation placeholders are ignored.

    Parameters
    ----------
    text : str
        The text to extract numbers from.

    Returns
    -------
    set[str]
        The distinct normalised dates and numbers.
    """
    text = PLACEHOLDER_PATTERN.sub(" ", text)
    found: set[str] = set()

    def keep_date(year: str, month: str, day: str) -> str:
        found.add(f"{int(year):04d}-{int(month):02d}-{int(day):02d}")
        return " "

    text = _DAY_FIRST_DATE.sub(lambda m: keep_date(m[3], m[2], m[1]), text)
    text = _YEAR_FIRST_DATE.sub(lambda m: keep_date(m[1], m[2], m[3]), text)
    found.update(f"{float(n.replace(',', '.')):g}" for n in _NUMBER.findall(text))
    return found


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

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "fragments"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        tokenizer = get_nlp().tokenizer
        summary = [token.text.lower() for token in tokenizer(row[RESPONSE_COLUMN])]
        text = [token.text.lower() for token in tokenizer(row[CONTEXT_COLUMN])]
        lengths = extractive_fragments(summary, text)
        values = {
            "coverage": sum(lengths) / len(summary),
            "density": sum(length**2 for length in lengths) / len(summary),
            "compression": len(text) / len(summary),
        }
        return [MetricResult(name, "simple", value) for name, value in values.items()]


@dataclass(frozen=True)
class NovelNgrams:
    """Percentage of distinct n-grams in the generated document not in the source.

    Degree of abstraction from Tang et al. (2023). Both texts are lowercased and
    tokenized without punctuation. Results: ``novel_1gram`` and ``novel_2gram``.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "novel_ngrams"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        # The notebook split on whitespace, so a word followed by punctuation
        # ("opname,") counted as novel even when the source contained it.
        summary = split_words(row[RESPONSE_COLUMN].lower(), keep_punctuation=False)
        source = split_words(row[CONTEXT_COLUMN].lower(), keep_punctuation=False)
        scores: dict[str, float] = {}
        for n in (1, 2):
            summary_ngrams = set(ngrams(summary, n))
            if summary_ngrams:
                novel = summary_ngrams - set(ngrams(source, n))
                scores[f"novel_{n}gram"] = len(novel) / len(summary_ngrams) * 100
        return [MetricResult(name, "simple", value) for name, value in scores.items()]


@dataclass(frozen=True)
class NovelNumbers:
    """Percentage of distinct numbers in the generated document not in the source.

    A rough check for invented doses, dates and measurements; see
    ``extract_numbers`` for how numbers are matched. Documents without numbers
    are skipped.

    Attributes
    ----------
    name : str
        Name of the metric.
    """

    name: str = "novel_numbers"

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        summary = extract_numbers(row[RESPONSE_COLUMN])
        if not summary:
            return []
        novel = summary - extract_numbers(row[CONTEXT_COLUMN])
        score = len(novel) / len(summary) * 100
        return [MetricResult("novel_numbers", "simple", score)]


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

    def keywords(self, text: str) -> set[str]:
        """Find the most frequent words of a text that are not stopwords.

        The notebook used RAKE for this, but counted the words of all RAKE
        phrases, which are exactly the words that are not stopwords or
        punctuation; the RAKE ranking had no effect.

        Parameters
        ----------
        text : str
            The text to extract keywords from.

        Returns
        -------
        set[str]
            The ``top_n`` keywords, lowercased.
        """
        words = Counter(
            word
            for word in split_words(text.lower(), keep_punctuation=False)
            if word not in STOP_WORDS
        )
        return {word for word, _ in words.most_common(self.top_n)}

    def compute(self, row: Row) -> list[MetricResult]:
        """Compute the metric for one generation, see ``SimpleMetric.compute``."""
        keywords = self.keywords(row[RESPONSE_COLUMN])
        source = split_words(row[CONTEXT_COLUMN].lower())
        deciles = [
            min(int(position / len(source) * 10), 9)
            for position, word in enumerate(source)
            if word in keywords
        ]
        if not deciles:
            return []
        counts = Counter(deciles).values()
        entropy = -sum(c / len(deciles) * math.log(c / len(deciles)) for c in counts)
        return [MetricResult("uniformity", "simple", entropy / math.log(10))]
