"""Dutch text processing shared by the simple metrics.

The processing follows the notebook the metrics were ported from:
https://github.com/yuwenchen31/automatic_evaluation_clinical_summary/blob/master/dutch_summary/metric_calculation.ipynb
"""

import re
import string
from functools import cache, lru_cache

import spacy

# Importing registers the "syllables" pipeline component with spaCy.
import spacy_syllables  # noqa: F401
from spacy.lang.nl.stop_words import STOP_WORDS
from spacy.language import Language
from spacy.tokens import Doc

SPACY_MODEL = "nl_core_news_sm"
# Anonymisation placeholders such as [PERSOON-1] say nothing about content quality.
PLACEHOLDER_PARTS = ("leeftijd", "persoon", "ziekenhuis")
PLACEHOLDER_PATTERN = re.compile(
    r"\[(?:" + "|".join(PLACEHOLDER_PARTS) + r")(?:-\d+)?\]", re.IGNORECASE
)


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
    sentences = (sentence.text.strip() for sentence in parse(text).sents)
    return [sentence for sentence in sentences if sentence]


def split_words(text: str, keep_punctuation: bool = True) -> list[str]:
    """Split a Dutch text into word and punctuation tokens with the spaCy tokenizer.

    Only the tokenizer runs, not the whole pipeline, because this is also used on
    long patient records. Whitespace tokens are left out.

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
    tokens = [token.text for token in get_nlp().tokenizer(text) if not token.is_space]
    if keep_punctuation:
        return tokens
    return [t for t in tokens if not all(c in string.punctuation for c in t)]


def is_stopword(word: str) -> bool:
    """Check whether a word is a Dutch stopword, ignoring case.

    Parameters
    ----------
    word : str
        The word to check.

    Returns
    -------
    bool
        True if the word is on the spaCy Dutch stopword list.
    """
    return word.lower() in STOP_WORDS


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
