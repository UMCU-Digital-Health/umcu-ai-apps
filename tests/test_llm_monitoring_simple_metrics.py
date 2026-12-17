import math
from dataclasses import replace

import pytest

pytest.importorskip("nl_core_news_lg")

from umcu_ai_apps.llm_monitoring.pipeline.data import Generation  # noqa: E402
from umcu_ai_apps.llm_monitoring.pipeline.metrics import (  # noqa: E402
    SIMPLE_METRICS,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.reference import (  # noqa: E402
    bleu,
    chrf,
    rouge,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.response import (  # noqa: E402
    self_bleu,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.sari import sari  # noqa: E402
from umcu_ai_apps.llm_monitoring.pipeline.metrics.source import (  # noqa: E402
    extractive_fragments,
    novel_ngrams,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.text import (  # noqa: E402
    lemmatize,
)

CONTEXT = (
    "Patiënte werd op 03-03-2025 opgenomen na een val. Röntgenfoto toonde een "
    "verplaatste mediale collumfractuur links. Op 05-03-2025 werd een "
    "gecementeerde hemiartroplastiek verricht. Het beloop was ongecompliceerd."
)
REFERENCE = (
    "Uw patiënte werd opgenomen met een collumfractuur links na een val. Er werd "
    "een hemiartroplastiek verricht. Het beloop was ongecompliceerd."
)
RESPONSE = (
    "Patiënte werd opgenomen met een mediale collumfractuur links. Er werd een "
    "gecementeerde hemiartroplastiek verricht. Zij werd ontslagen naar huis."
)


def make_generation(**fields: str | None) -> Generation:
    generation = Generation(
        "1", context=CONTEXT, response=RESPONSE, reference=REFERENCE
    )
    return replace(generation, **fields)


@pytest.mark.parametrize("metric", SIMPLE_METRICS, ids=lambda m: m.name)
def test_metric_smoke(metric):
    values = metric.compute(make_generation())

    assert values
    assert all(math.isfinite(value) for value in values.values())


def test_metric_names_are_unique():
    names = [metric.name for metric in SIMPLE_METRICS]
    results = [
        name for metric in SIMPLE_METRICS for name in metric.compute(make_generation())
    ]

    assert len(names) == len(set(names))
    assert len(results) == len(set(results))


def test_identical_texts_score_maximal_overlap():
    generation = make_generation(response=REFERENCE)

    assert bleu(generation)["bleu"] == pytest.approx(100)
    assert chrf(generation)["chrf_plus_plus"] == pytest.approx(100)


def test_sari_is_maximal_when_everything_is_identical():
    generation = make_generation(response=CONTEXT, reference=CONTEXT)

    assert sari(generation)["sari"] == pytest.approx(100)


@pytest.mark.parametrize("metric", [bleu, chrf, rouge, sari])
def test_reference_metrics_skip_missing_reference(metric):
    assert metric(make_generation(reference=None)) == {}


def test_lemmatize_drops_placeholders_but_keeps_words_containing_them():
    lemmas = lemmatize(
        "Na ziekenhuisopname werd [PERSOON-1] naar [ZIEKENHUIS] verwezen."
    )

    assert "ziekenhuisopname" in lemmas.split()
    assert "PERSOON-1" not in lemmas and "ZIEKENHUIS" not in lemmas


def test_self_bleu_skips_single_sentence():
    assert self_bleu(make_generation(response="Eén enkele zin.")) == {}


def test_extractive_fragments_takes_longest_match():
    summary = "de kat zat op de mat".split()
    text = "de kat zat daar en de kat zat op de mat".split()

    assert extractive_fragments(summary, text) == [6]
    assert extractive_fragments(["hond"], text) == []


def test_novel_ngrams_ignore_punctuation_and_case():
    generation = make_generation(
        context="De opname verliep goed.", response="Opname, verliep goed!"
    )

    assert novel_ngrams(generation) == {"novel_1gram": 0, "novel_2gram": 0}
