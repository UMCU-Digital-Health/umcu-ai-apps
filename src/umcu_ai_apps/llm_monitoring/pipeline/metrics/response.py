"""Simple metrics on the generated document alone."""

from statistics import mean

from sacrebleu.metrics import BLEU

from umcu_ai_apps.llm_monitoring.pipeline.data import Generation
from umcu_ai_apps.llm_monitoring.pipeline.metrics.text import parse, sentences

_BLEU = BLEU()


def self_bleu(generation: Generation) -> dict[str, float]:
    """Mean BLEU of each sentence against the other sentences of the document.

    A high score means the document repeats itself. Documents with fewer than two
    sentences get no value.
    """
    parts = sentences(generation.response)
    if len(parts) < 2:
        return {}
    # The notebook returned inside the loop, so it only scored the first
    # sentence; here every sentence is scored, as its description intends.
    scores = [
        _BLEU.corpus_score(
            [sentence],
            [[other] for j, other in enumerate(parts) if j != i],
        ).score
        for i, sentence in enumerate(parts)
    ]
    return {"self_bleu": mean(scores)}


def readability(generation: Generation) -> dict[str, float]:
    """Flesch-Douma reading ease of the generated document; higher is easier.

    The Dutch adaptation of Flesch Reading Ease (Douma, 1960). The notebook used
    the English constants, which score Dutch texts too low because Dutch words
    have more syllables on average.
    """
    text = generation.response
    words = [token for token in parse(text) if not (token.is_punct or token.is_space)]
    if not words:
        return {}
    syllables = sum(token._.syllables_count or 0 for token in words)
    # The notebook divided the syllables by all tokens, punctuation included;
    # its own formula divides by the number of words.
    score = (
        206.835 - 0.93 * len(words) / len(sentences(text)) - 77 * syllables / len(words)
    )
    return {"readability": score}
