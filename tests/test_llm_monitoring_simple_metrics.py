import math

import pytest

pytest.importorskip("nl_core_news_lg")

from umcu_ai_apps.llm_monitoring.pipeline.metrics import (  # noqa: E402
    SIMPLE_METRICS,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (  # noqa: E402
    MetricResult,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.bleu import (  # noqa: E402
    Bleu,
    SelfBleu,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.rouge import (  # noqa: E402
    Rouge,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.sari import (  # noqa: E402
    Sari,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.source import (  # noqa: E402
    NovelNgrams,
    extractive_fragments,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.text import (  # noqa: E402
    lemmatize,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.translation import (  # noqa: E402
    Chrf,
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


def make_row(**columns: str | None) -> dict[str, str | None]:
    row = {
        "generation_id": "1",
        "context": CONTEXT,
        "response": RESPONSE,
        "reference": REFERENCE,
    }
    row.update(columns)
    return row


def values(results: list[MetricResult]) -> dict[str, float]:
    return {r.metric_name: r.value for r in results}


@pytest.mark.parametrize("metric", SIMPLE_METRICS, ids=lambda m: m.name)
def test_metric_smoke(metric):
    results = metric.compute(make_row())

    assert results
    assert all(r.metric_type == "simple" for r in results)
    assert all(math.isfinite(r.value) for r in results)


def test_metric_names_are_unique():
    names = [metric.name for metric in SIMPLE_METRICS]
    results = [r.metric_name for m in SIMPLE_METRICS for r in m.compute(make_row())]

    assert len(names) == len(set(names))
    assert len(results) == len(set(results))


def test_identical_texts_score_maximal_overlap():
    row = make_row(response=REFERENCE)

    assert values(Bleu().compute(row))["bleu"] == pytest.approx(100)
    assert values(Chrf().compute(row))["chrf_plus_plus"] == pytest.approx(100)


def test_sari_is_maximal_when_everything_is_identical():
    row = make_row(response=CONTEXT, reference=CONTEXT)

    assert values(Sari().compute(row))["sari"] == pytest.approx(100)


@pytest.mark.parametrize("metric", [Bleu(), Chrf(), Rouge(), Sari()])
def test_reference_metrics_skip_missing_reference(metric):
    row = make_row()
    del row["reference"]

    assert metric.compute(make_row(reference=None)) == []
    assert metric.compute(row) == []


def test_lemmatize_drops_placeholders_but_keeps_words_containing_them():
    lemmas = lemmatize(
        "Na ziekenhuisopname werd [PERSOON-1] naar [ZIEKENHUIS] verwezen."
    )

    assert "ziekenhuisopname" in lemmas.split()
    assert "PERSOON-1" not in lemmas and "ZIEKENHUIS" not in lemmas


def test_self_bleu_skips_single_sentence():
    assert SelfBleu().compute(make_row(response="Eén enkele zin.")) == []


def test_extractive_fragments_takes_longest_match():
    summary = "de kat zat op de mat".split()
    text = "de kat zat daar en de kat zat op de mat".split()

    assert extractive_fragments(summary, text) == [6]
    assert extractive_fragments(["hond"], text) == []


def test_novel_ngrams_ignore_punctuation_and_case():
    row = make_row(context="De opname verliep goed.", response="Opname, verliep goed!")

    assert values(NovelNgrams().compute(row)) == {
        "novel_1gram": 0,
        "novel_2gram": 0,
    }
