"""Loading of the export data the metrics are computed on."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

type ExportData = pd.DataFrame
"""One row per generation.

Required columns, always present and filled (``REQUIRED_COLUMNS``):

- ``generation_id``: unique identifier of the generation.
- ``context``: the input the response was generated from, as one non-empty text.
- ``response``: the generated text, not empty.

Optional columns, which may be absent or contain missing values
(``OPTIONAL_COLUMNS``); metrics see them as None in a ``Generation``:

- ``reference``: a reference text written by a human to compare the response to.
- ``department``: department the generation belongs to.
"""

REQUIRED_COLUMNS = ["generation_id", "context", "response"]
OPTIONAL_COLUMNS = ["reference", "department"]

REFERENCE_DESCRIPTION = "Ontslagbrief"


@dataclass
class GeneratedDocumentFiles:
    """Export files of documents generated from patient records, for a batch run.

    Attributes
    ----------
    dossier_path : Path
        Parquet file with the patient record notes, including the reference
        document.
    generated_path : Path
        Parquet file with the generated documents.
    """

    dossier_path: Path
    generated_path: Path


@dataclass
class ExportInfo:
    """Description of an export; one export is one monitoring run.

    Attributes
    ----------
    source : GeneratedDocumentFiles | ExportData
        Where the data comes from: export files on disk, or data that is already
        in memory, e.g. a single generation as a one-row DataFrame.
    project : str
        Project the export belongs to.
    model : str
        LLM model that generated the evaluated responses (not the judge model).
    """

    source: GeneratedDocumentFiles | ExportData
    project: str
    model: str


@dataclass(frozen=True)
class Generation:
    """One generation of the export, as the metrics see it.

    Attributes
    ----------
    generation_id : str
        Unique identifier of the generation.
    context : str
        The input the response was generated from.
    response : str
        The generated text.
    reference : str | None
        A reference text written by a human, or None if there is none.
    department : str | None
        Department the generation belongs to, or None if unknown.
    """

    generation_id: str
    context: str
    response: str
    reference: str | None = None
    department: str | None = None


def _format_sections(generated_doc: str) -> str:
    """Join the JSON sections of a generated document into one text."""
    sections: dict[str, str] = json.loads(generated_doc)
    return "\n\n".join(f"{title}:\n{text}" for title, text in sections.items())


def _read_generated(path: Path) -> pd.DataFrame:
    """Read the generated documents, without the failed generations."""
    generated = pd.read_parquet(
        path, columns=["enc_id", "department", "generated_doc", "success_indicator"]
    )
    failed = ~generated["success_indicator"]
    if failed.any():
        logger.warning(f"Skipping {failed.sum()} failed generations.")
    generated = generated[~failed]
    return generated.assign(response=generated["generated_doc"].map(_format_sections))


def _read_dossiers(path: Path) -> pd.DataFrame:
    """Read the record notes into one context and reference per encounter."""
    notes = pd.read_parquet(path, columns=["enc_id", "date", "description", "content"])
    empty = notes["content"].isna()
    if empty.any():
        logger.warning(f"Skipping {empty.sum()} notes without content.")
    notes = notes[~empty].fillna({"description": ""})
    is_reference = notes["description"] == REFERENCE_DESCRIPTION
    reference = notes[is_reference].set_index("enc_id")["content"].rename("reference")

    # A stable sort keeps notes from the same day in their original order.
    record = notes[~is_reference].sort_values(["enc_id", "date"], kind="stable")
    context = (
        (
            record["date"].astype(str)
            + " - "
            + record["description"]
            + ":\n"
            + record["content"]
        )
        .groupby(record["enc_id"])
        .agg("\n\n".join)
        .rename("context")
    )
    return context.to_frame().join(reference, how="left").reset_index()


def _validate(data: ExportData) -> None:
    """Raise a ValueError if the data does not meet the ``ExportData`` contract."""
    missing = [column for column in REQUIRED_COLUMNS if column not in data]
    if missing:
        raise ValueError(f"Export data is missing required columns: {missing}.")
    if data.empty:
        raise ValueError("Export data contains no generations.")
    if data[REQUIRED_COLUMNS].isna().any().any():
        raise ValueError(
            f"Export data has missing values in required columns {REQUIRED_COLUMNS}."
        )
    for column in ["context", "response"]:
        if data[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"Export data has empty texts in column {column!r}.")
    ids = data["generation_id"]
    duplicates = ids[ids.duplicated()].unique().tolist()
    if duplicates:
        raise ValueError(f"Export data has duplicate generation ids: {duplicates}.")


def load_export(export: ExportInfo) -> ExportData:
    """Load the export data, from files or from memory.

    Data in memory is used as given. For export files, see
    ``load_generated_document_files``. Both are validated the same way.

    Parameters
    ----------
    export : ExportInfo
        The export to load.

    Returns
    -------
    ExportData
        The loaded export data.

    Raises
    ------
    ValueError
        If the data has no rows, a required column is absent or has missing
        values, ``context`` or ``response`` has empty texts, or a ``generation_id``
        occurs more than once.
    """
    if isinstance(export.source, GeneratedDocumentFiles):
        data = load_generated_document_files(export.source)
    else:
        data = export.source
    _validate(data)
    return data


def to_generations(data: ExportData) -> list[Generation]:
    """Turn export data into one ``Generation`` per row.

    Parameters
    ----------
    data : ExportData
        The loaded export data.

    Returns
    -------
    list[Generation]
        The generations, in the order of the rows.
    """
    # pandas marks missing values as NaN; the metrics and the database expect None.
    rows = data.astype(object).where(data.notna(), None).to_dict("records")
    return [
        Generation(
            generation_id=str(row["generation_id"]),
            context=row["context"],
            response=row["response"],
            reference=row.get("reference"),
            department=row.get("department"),
        )
        for row in rows
    ]


def load_generated_document_files(files: GeneratedDocumentFiles) -> ExportData:
    """Load export files into one row per generated document.

    The encounter id becomes ``generation_id``, the patient record ``context``
    and the note with description ``REFERENCE_DESCRIPTION`` in the record
    ``reference``. Failed generations and encounters without a patient record are
    skipped with a warning. Encounters without a reference note get a missing
    ``reference``.

    Parameters
    ----------
    files : GeneratedDocumentFiles
        The export files to load.

    Returns
    -------
    ExportData
        The loaded export data.

    Raises
    ------
    pandas.errors.MergeError
        If an encounter occurs more than once in the generated documents or has
        more than one reference note.
    """
    generated = _read_generated(files.generated_path)
    dossiers = _read_dossiers(files.dossier_path)
    data = generated.merge(dossiers, on="enc_id", how="inner", validate="one_to_one")

    skipped = len(generated) - len(data)
    if skipped:
        logger.warning(f"Skipping {skipped} encounters without a patient record.")
    missing_reference = data["reference"].isna().sum()
    if missing_reference:
        logger.warning(f"{missing_reference} encounters have no reference note.")
    logger.info(f"Loaded {len(data)} generations from the export.")
    data = data.rename(columns={"enc_id": "generation_id"})
    return data[REQUIRED_COLUMNS + OPTIONAL_COLUMNS].reset_index(drop=True)
