"""Loading of the export data the metrics are computed on."""

from dataclasses import dataclass
from pathlib import Path

# Placeholder: the actual format (e.g. a DataFrame) is decided during the hackathon.
type ExportData = list[dict[str, str]]


@dataclass
class ExportInfo:
    """Description of an export; one export is one monitoring run.

    Attributes
    ----------
    path : Path
        Path to the export file.
    project : str
        Project the export belongs to.
    model : str
        LLM model that generated the evaluated responses (not the judge model).
    """

    path: Path
    project: str
    model: str


def load_export(export: ExportInfo) -> ExportData:
    """Load an export file into memory.

    Parameters
    ----------
    export : ExportInfo
        The export to load.

    Returns
    -------
    ExportData
        The loaded export data.
    """
    raise NotImplementedError
