"""Dutch text processing shared by the simple metrics.

The processing follows the notebook the metrics were ported from:
https://github.com/yuwenchen31/automatic_evaluation_clinical_summary/blob/master/dutch_summary/metric_calculation.ipynb

Unlike the notebook, which also used NLTK, all text is split by one spaCy pipeline, so
every metric sees the same words and sentences.
"""

import re
from functools import cache, lru_cache

import spacy

# Importing registers the "syllables" pipeline component with spaCy.
import spacy_syllables  # noqa: F401
from spacy.language import Language
from spacy.tokens import Doc

SPACY_MODEL = "nl_core_news_lg"
# Anonymisation placeholders such as [PERSOON-1] say nothing about content quality.
# spaCy splits off the brackets, which are dropped as punctuation.
PLACEHOLDER = re.compile(r"(PERSOON|LEEFTIJD|ZIEKENHUIS)(-\d+)?")


@cache
def get_nlp() -> Language:
    """Load the Dutch spaCy pipeline, with syllable counting added.

    Returns
    -------
    Language
        The loaded spaCy pipeline.
    """
    nlp = spacy.load(SPACY_MODEL)
    nlp.add_pipe("syllables", after="tagger")
    return nlp


# Several metrics parse the same document; caching avoids parsing it again.
@lru_cache(maxsize=256)
def parse(text: str) -> Doc:
    """Parse a text with the Dutch spaCy pipeline.

    Parameters
    ----------
    text : str
        The text to parse.

    Returns
    -------
    Doc
        The parsed document.
    """
    return get_nlp()(text)


def sentences(text: str) -> list[str]:
    """Split a Dutch text into sentences with the spaCy pipeline.

    Parameters
    ----------
    text : str
        The text to split.

    Returns
    -------
    list[str]
        The sentences, without surrounding whitespace.
    """
    # Blank lines between sections come out as sentences of whitespace only.
    return [sent.text.strip() for sent in parse(text).sents if sent.text.strip()]


def words(text: str) -> list[str]:
    """Split a Dutch text into lowercased words, without punctuation.

    Parameters
    ----------
    text : str
        The text to split.

    Returns
    -------
    list[str]
        The words, in order.
    """
    # Only the tokenizer runs, as the full pipeline is slow on long patient records.
    tokens = get_nlp().tokenizer(text)
    return [token.lower_ for token in tokens if not (token.is_punct or token.is_space)]


def lemmatize(text: str) -> str:
    """Lemmatize a text and drop stopwords, punctuation and placeholders.

    Parameters
    ----------
    text : str
        The text to process.

    Returns
    -------
    str
        The remaining lemmas, joined by spaces.
    """
    return " ".join(
        token.lemma_
        for token in parse(text)
        if not token.is_stop
        and not token.is_punct
        and not token.is_space
        and not PLACEHOLDER.fullmatch(token.text)
    )


def ngrams(tokens: list[str], n: int) -> list[tuple[str, ...]]:
    """Return all n-grams of a token list, in order.

    Parameters
    ----------
    tokens : list[str]
        The tokens.
    n : int
        The n-gram size.

    Returns
    -------
    list[tuple[str, ...]]
        The n-grams.
    """
    return [tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]
