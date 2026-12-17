import json
from datetime import date
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas", reason="needs the llm-monitoring extra")

from umcu_ai_apps.llm_monitoring.pipeline.data import (  # noqa: E402
    OPTIONAL_COLUMNS,
    REQUIRED_COLUMNS,
    ExportInfo,
    GeneratedDocumentFiles,
    Generation,
    load_export,
    to_generations,
)

MOCK_DATA = Path(__file__).parents[1] / "data" / "processed" / "mock_data"


def _write_export(
    tmp_path: Path, notes: list[tuple], generated: list[tuple]
) -> ExportInfo:
    dossier_path = tmp_path / "dossier.parquet"
    generated_path = tmp_path / "generated.parquet"
    pd.DataFrame(
        notes, columns=["enc_id", "date", "description", "content"]
    ).to_parquet(dossier_path)
    pd.DataFrame(
        [
            (enc_id, "ORT", json.dumps(sections), success)
            for enc_id, sections, success in generated
        ],
        columns=["enc_id", "department", "generated_doc", "success_indicator"],
    ).to_parquet(generated_path)
    return ExportInfo(
        GeneratedDocumentFiles(dossier_path, generated_path),
        project="test",
        model="test",
    )


def test_load_mock_export() -> None:
    export = ExportInfo(
        GeneratedDocumentFiles(
            MOCK_DATA / "evaluation_data.parquet",
            MOCK_DATA / "bulk_generated_docs_gpt.parquet",
        ),
        project="ORT",
        model="gpt",
    )

    data = load_export(export)

    assert list(data.columns) == REQUIRED_COLUMNS + OPTIONAL_COLUMNS
    assert len(data) == 17
    assert data.notna().all().all()
    assert not data["context"].str.contains("Ontslagbrief").any()


def test_context_is_sorted_by_date_and_excludes_reference(tmp_path: Path) -> None:
    export = _write_export(
        tmp_path,
        notes=[
            (1, date(2025, 1, 2), "Beloop", "second"),
            (1, date(2025, 1, 3), "Ontslagbrief", "reference letter"),
            (1, date(2025, 1, 1), "Anamnese", "first"),
        ],
        generated=[(1, {"Reden van opname": "fracture"}, True)],
    )

    row = load_export(export).iloc[0]

    assert (
        row["context"]
        == "2025-01-01 - Anamnese:\nfirst\n\n2025-01-02 - Beloop:\nsecond"
    )
    assert row["reference"] == "reference letter"
    assert row["response"] == "Reden van opname:\nfracture"


def test_skips_failed_generations_and_keeps_missing_references(tmp_path: Path) -> None:
    export = _write_export(
        tmp_path,
        notes=[
            (1, date(2025, 1, 1), "Anamnese", "a"),
            (1, date(2025, 1, 2), "Ontslagbrief", "letter"),
            (2, date(2025, 1, 1), "Anamnese", "b"),
            (2, date(2025, 1, 2), "Ontslagbrief", "letter"),
            (3, date(2025, 1, 1), "Anamnese", "no reference letter"),
        ],
        generated=[
            (1, {"A": "x"}, True),
            (2, {"A": "x"}, False),
            (3, {"A": "x"}, True),
        ],
    )

    data = load_export(export)

    assert data["generation_id"].tolist() == [1, 3]
    assert data["reference"].isna().tolist() == [False, True]


def test_skips_notes_without_content(tmp_path: Path) -> None:
    export = _write_export(
        tmp_path,
        notes=[
            (1, date(2025, 1, 1), "Anamnese", "first"),
            (1, date(2025, 1, 2), "Beloop", None),
            (1, date(2025, 1, 3), None, "untitled"),
        ],
        generated=[(1, {"A": "x"}, True)],
    )

    row = load_export(export).iloc[0]

    assert row["context"] == "2025-01-01 - Anamnese:\nfirst\n\n2025-01-03 - :\nuntitled"


def test_duplicate_reference_raises(tmp_path: Path) -> None:
    export = _write_export(
        tmp_path,
        notes=[
            (1, date(2025, 1, 1), "Anamnese", "a"),
            (1, date(2025, 1, 2), "Ontslagbrief", "letter"),
            (1, date(2025, 1, 2), "Ontslagbrief", "another letter"),
        ],
        generated=[(1, {"A": "x"}, True)],
    )

    with pytest.raises(pd.errors.MergeError):
        load_export(export)


def test_single_generation_in_memory() -> None:
    generation = {"generation_id": "a1", "context": "record", "response": "letter"}
    export = ExportInfo(pd.DataFrame([generation]), project="test", model="test")

    data = load_export(export)

    assert data.to_dict("records") == [generation]


@pytest.mark.parametrize(
    "generation",
    [
        {"context": "record", "response": "letter"},
        {"generation_id": "a1", "context": "record"},
        {"generation_id": "a1", "context": "record", "response": None},
    ],
)
def test_missing_required_column_raises(generation: dict[str, str | None]) -> None:
    export = ExportInfo(pd.DataFrame([generation]), project="test", model="test")

    with pytest.raises(ValueError, match="required column"):
        load_export(export)


@pytest.mark.parametrize(
    ("generations", "message"),
    [
        ([], "no generations"),
        (
            [{"generation_id": "a1", "context": "record", "response": " "}],
            "empty texts",
        ),
        (
            [
                {"generation_id": "a1", "context": "record", "response": "letter"},
                {"generation_id": "a1", "context": "other", "response": "letter"},
            ],
            "duplicate generation ids",
        ),
    ],
)
def test_invalid_export_data_raises(
    generations: list[dict[str, str]], message: str
) -> None:
    data = pd.DataFrame(generations, columns=["generation_id", "context", "response"])
    export = ExportInfo(data, project="test", model="test")

    with pytest.raises(ValueError, match=message):
        load_export(export)


def test_to_generations_turns_missing_values_into_none() -> None:
    data = pd.DataFrame(
        [
            {"generation_id": 1, "context": "c", "response": "r", "reference": "ref"},
            {"generation_id": 2, "context": "c", "response": "r", "reference": None},
        ]
    )

    assert to_generations(data) == [
        Generation("1", context="c", response="r", reference="ref"),
        Generation("2", context="c", response="r"),
    ]
