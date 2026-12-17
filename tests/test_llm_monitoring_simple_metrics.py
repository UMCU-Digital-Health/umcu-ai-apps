import math

import pandas as pd
import pytest

pytest.importorskip("nl_core_news_lg")

from umcu_ai_apps.llm_monitoring.pipeline.metrics import (  # noqa: E402
    SIMPLE_METRICS,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.bleu import (  # noqa: E402
    Bleu,
    SelfBleu,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.divergence import (  # noqa: E402
    js_divergence,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.diversity import (  # noqa: E402
    distinct_n,
    mtld,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.sari import (  # noqa: E402
    Sari,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.scoring import (  # noqa: E402
    score_per_generation,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.source import (  # noqa: E402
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
    "Patiënte werd opgenomen met een mediale collumfractuur links. Er werd een "
    "gecementeerde hemiartroplastiek verricht. Zij werd ontslagen naar huis."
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


@pytest.mark.parametrize("metric", SIMPLE_METRICS, ids=lambda m: m.name)
def test_metric_smoke(metric):
    data = pd.DataFrame([make_row(), make_row(generation_id="2")])

    results = metric.compute(data)

    assert results
    assert {r.generation_id for r in results} == {"1", "2"}
    assert all(r.metric_type == "simple" for r in results)
    assert all(math.isfinite(r.value) for r in results)


def test_metric_names_are_unique():
    data = pd.DataFrame([make_row()])

    names = [metric.name for metric in SIMPLE_METRICS]
    results = [r.metric_name for m in SIMPLE_METRICS for r in m.compute(data)]

    assert len(names) == len(set(names))
    assert len(results) == len(set(results))


def test_reference_metrics_skip_generations_without_reference():
    data = pd.DataFrame(
        [
            make_row(),
            {**make_row(generation_id="2"), "reference": None},
            make_row(generation_id="3", reference=" "),
        ]
    )

    assert {r.generation_id for r in Bleu().compute(data)} == {"1"}
    assert {r.generation_id for r in SelfBleu().compute(data)} == {"1", "2", "3"}


def test_reference_metrics_skip_export_without_reference_column():
    data = pd.DataFrame([make_row()]).drop(columns="reference")

    assert Bleu().compute(data) == []
    assert SelfBleu().compute(data)


def test_score_per_generation_keeps_each_generation_and_skips_nan():
    data = pd.DataFrame({"generation_id": [1, 2, 3], "text": ["1", "3", "nan"]})

    results = score_per_generation(
        data, lambda row: {"value": float(row["text"])}, ("text",)
    )
    no_results = score_per_generation(data, lambda row: {}, ("text",))

    assert [(r.generation_id, r.value) for r in results] == [("1", 1.0), ("2", 3.0)]
    assert no_results == []


def test_score_per_generation_adds_department_if_filled():
    data = pd.DataFrame(
        {
            "generation_id": [1, 2, 3],
            "text": ["1", "2", "3"],
            "department": ["ORT", None, " "],
        }
    )

    results = score_per_generation(
        data, lambda row: {"value": float(row["text"])}, ("text",)
    )
    without_column = score_per_generation(
        data.drop(columns="department"), lambda row: {"value": 1.0}, ("text",)
    )

    assert [(r.generation_id, r.department) for r in results] == [
        ("1", "ORT"),
        ("2", None),
        ("3", None),
    ]
    assert all(r.department is None for r in without_column)


def test_identical_texts_score_maximal_overlap():
    row = make_row(response=REFERENCE)

    assert Bleu().score(row)["bleu"] == pytest.approx(100)
    assert Chrf().score(row)["chrf_plus"] == pytest.approx(100)
    assert js_divergence(REFERENCE, REFERENCE) == pytest.approx(0)


def test_sari_is_maximal_when_everything_is_identical():
    row = make_row(response=CONTEXT, reference=CONTEXT)

    assert Sari().score(row)["sari"] == pytest.approx(100)


def test_self_bleu_skips_single_sentence():
    assert SelfBleu().score(make_row(response="Eén enkele zin.")) == {}


def test_js_divergence_without_overlap_is_nan():
    assert math.isnan(js_divergence("appel peer", "kers banaan"))


def test_extractive_fragments_takes_longest_match():
    summary = "de kat zat op de mat".split()
    text = "de kat zat daar en de kat zat op de mat".split()

    assert extractive_fragments(summary, text) == [6]
    assert extractive_fragments(["hond"], text) == []


def test_mtld_of_repeated_word():
    # A factor ends every 10 tokens (the minimum length), but the last 10 tokens
    # reach the end of the text and count as a partial factor, as in taaled.
    factors = 9 + (1 - 0.1) / (1 - 0.72)

    assert mtld(["a"] * 100) == pytest.approx(100 / factors)


def test_distinct_n_counts_over_all_sentences():
    # 10 tokens with 5 distinct ones; the notebook would divide by the 5 tokens of
    # the last sentence only.
    assert distinct_n("Ik zie de kat. Ik zie de kat.", 1) == pytest.approx(0.5)
