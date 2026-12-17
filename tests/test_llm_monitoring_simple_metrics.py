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
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.document import (  # noqa: E402
    Placeholders,
    ResponseLength,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.sari import (  # noqa: E402
    Sari,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.source import (  # noqa: E402
    NovelNgrams,
    NovelNumbers,
    extract_numbers,
    extractive_fragments,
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
    "Patiënte werd opgenomen met een mediale collumfractuur links. Op 05-03-2025 "
    "werd een gecementeerde hemiartroplastiek verricht. Zij werd ontslagen naar huis."
)


def make_row(**columns: str) -> dict[str, str]:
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


def test_response_length_counts_words_without_punctuation():
    row = make_row(response="Patiënte werd ontslagen, naar huis.")

    assert values(ResponseLength().compute(row)) == {"response_length": 5}


def test_placeholders_are_counted():
    row = make_row(response="Geachte [PERSOON-1], uw patiënt ([leeftijd-2]) en [ORT].")

    assert values(Placeholders().compute(row)) == {"placeholders": 2}


def test_extract_numbers_normalises_dates_and_values():
    letter = "Op 7-5-2025 werd 2,5 mg gegeven aan [PERSOON-1]; flexie 0-60."
    record = "2025-05-07 - Beloop: 2.5 mg gegeven. ROM 0-60."

    assert extract_numbers(letter) == {"2025-05-07", "2.5", "0", "60"}
    assert extract_numbers(letter) == extract_numbers(record)


def test_novel_numbers_flags_invented_date():
    row = make_row(context="2025-05-07 - Beloop: ORIF.", response="ORIF op 08-05-2025.")

    assert values(NovelNumbers().compute(row)) == {"novel_numbers": 100}


def test_novel_numbers_skips_document_without_numbers():
    assert NovelNumbers().compute(make_row(response="Geen getallen hier.")) == []
