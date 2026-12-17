"""Dutch text processing shared by the simple metrics.

The processing follows the notebook the metrics were ported from:
https://github.com/yuwenchen31/automatic_evaluation_clinical_summary/blob/master/dutch_summary/metric_calculation.ipynb
"""

import re
import string
from functools import cache, lru_cache

import nltk
import spacy

# Importing registers the "syllables" pipeline component with spaCy.
import spacy_syllables  # noqa: F401
from spacy.language import Language
from spacy.tokens import Doc

SPACY_MODEL = "nl_core_news_lg"
NLTK_PACKAGES = {
    "punkt_tab": "tokenizers/punkt_tab",
    "stopwords": "corpora/stopwords",
}
# Anonymisation placeholders such as [PERSOON-1] say nothing about content quality.
PLACEHOLDER_PARTS = ("leeftijd", "persoon", "ziekenhuis")
PLACEHOLDER_PATTERN = re.compile(
    r"\[(?:" + "|".join(PLACEHOLDER_PARTS) + r")(?:-\d+)?\]", re.IGNORECASE
)


@cache
def ensure_nltk_data() -> None:
    """Download the NLTK data the metrics need, if it is not present yet."""
    for package, resource in NLTK_PACKAGES.items():
        try:
            nltk.data.find(resource)
        except LookupError:
            nltk.download(package, quiet=True)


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


def split_sentences(text: str) -> list[str]:
    """Split a Dutch text into sentences with NLTK.

    Parameters
    ----------
    text : str
        The text to split.

    Returns
    -------
    list[str]
        The sentences.
    """
    ensure_nltk_data()
    return nltk.sent_tokenize(text, language="dutch")


def split_words(text: str, keep_punctuation: bool = True) -> list[str]:
    """Split a Dutch text into word and punctuation tokens with NLTK.

    Parameters
    ----------
    text : str
        The text to split.
    keep_punctuation : bool
        Whether to keep tokens that consist of punctuation only, such as "," or
        "...".

    Returns
    -------
    list[str]
        The tokens.
    """
    ensure_nltk_data()
    tokens = nltk.word_tokenize(text, language="dutch")
    if keep_punctuation:
        return tokens
    return [t for t in tokens if not all(c in string.punctuation for c in t)]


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
        and not any(part in token.lemma_.lower() for part in PLACEHOLDER_PARTS)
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
