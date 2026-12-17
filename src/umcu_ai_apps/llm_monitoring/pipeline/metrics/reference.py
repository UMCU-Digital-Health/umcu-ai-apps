"""Simple metrics that compare the generated document to the reference.

Generations without a reference get no values.
"""

from rouge_metric import PyRouge
from sacrebleu.metrics import BLEU, CHRF

from umcu_ai_apps.llm_monitoring.pipeline.data import Generation
from umcu_ai_apps.llm_monitoring.pipeline.metrics.text import lemmatize

_BLEU = BLEU()
_CHRF_PLUS_PLUS = CHRF(word_order=2)
_ROUGE = PyRouge(rouge_n=(1, 2), rouge_l=True)


def bleu(generation: Generation) -> dict[str, float]:
    """SacreBLEU score of the generated document against the reference."""
    if not generation.reference:
        return {}
    result = _BLEU.corpus_score([generation.response], [[generation.reference]])
    return {"bleu": result.score}


def chrf(generation: Generation) -> dict[str, float]:
    """Character n-gram F-score with word unigrams and bigrams (chrF++)."""
    if not generation.reference:
        return {}
    result = _CHRF_PLUS_PLUS.corpus_score(
        [generation.response], [[generation.reference]]
    )
    return {"chrf_plus_plus": result.score}


def rouge(generation: Generation) -> dict[str, float]:
    """ROUGE F-scores ``rouge_1``, ``rouge_2`` and ``rouge_l`` against the reference.

    Both texts are lemmatized, without stopwords and punctuation, first.
    """
    if not generation.reference:
        return {}
    scores = _ROUGE.evaluate(
        [lemmatize(generation.response)], [[lemmatize(generation.reference)]]
    )
    return {name.replace("-", "_"): scores[name]["f"] for name in scores}
