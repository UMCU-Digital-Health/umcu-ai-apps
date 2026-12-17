"""Simple metrics that compare the generated document to the reference.

Generations without a reference get no values.
"""

from rouge_metric import PyRouge
from sacrebleu.metrics import BLEU, CHRF

from umcu_ai_apps.llm_monitoring.pipeline.data import REFERENCE_COLUMN, RESPONSE_COLUMN
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import Row
from umcu_ai_apps.llm_monitoring.pipeline.metrics.text import lemmatize

_BLEU = BLEU()
_CHRF_PLUS_PLUS = CHRF(word_order=2)
_ROUGE = PyRouge(rouge_n=(1, 2), rouge_l=True)


def bleu(row: Row) -> dict[str, float]:
    """SacreBLEU score of the generated document against the reference."""
    if not row.get(REFERENCE_COLUMN):
        return {}
    result = _BLEU.corpus_score([row[RESPONSE_COLUMN]], [[row[REFERENCE_COLUMN]]])
    return {"bleu": result.score}


def chrf(row: Row) -> dict[str, float]:
    """Character n-gram F-score with word unigrams and bigrams (chrF++)."""
    if not row.get(REFERENCE_COLUMN):
        return {}
    result = _CHRF_PLUS_PLUS.corpus_score(
        [row[RESPONSE_COLUMN]], [[row[REFERENCE_COLUMN]]]
    )
    return {"chrf_plus_plus": result.score}


def rouge(row: Row) -> dict[str, float]:
    """ROUGE F-scores ``rouge_1``, ``rouge_2`` and ``rouge_l`` against the reference.

    Both texts are lemmatized, without stopwords and punctuation, first.
    """
    if not row.get(REFERENCE_COLUMN):
        return {}
    scores = _ROUGE.evaluate(
        [lemmatize(row[RESPONSE_COLUMN])], [[lemmatize(row[REFERENCE_COLUMN])]]
    )
    return {name.replace("-", "_"): scores[name]["f"] for name in scores}
