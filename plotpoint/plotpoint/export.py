"""CSV export in the NE111 two-header-row format (pure Python, no Streamlit).

Layout for datasets D1..DN (in explorer order)::

    row 1:  D1 name, (blank), D2 name, (blank), ...
    row 2:  X label, Y label, X label, Y label, ...
    row 3+: x, y,             x, y,             ...   (one point per row)

Shorter datasets are padded with empty cells so every row has 2N cells.
No IDs, pixel coordinates or other metadata are written.
"""

from __future__ import annotations

import csv
import io
import math

from .model import Dataset, Document


class ExportError(ValueError):
    """Export is not possible; the message is shown to the user."""


def format_number(value: float, significant: int | None = None) -> str:
    """Format a coordinate.

    ``significant=None`` (default) writes the shortest text that reads back as
    exactly the same float (no precision lost, no invented digits), and writes
    whole numbers without a trailing ".0", matching the NE111 handout example.
    """
    value = float(value)
    if not math.isfinite(value):
        raise ExportError("Cannot export a non-finite coordinate.")
    if value == 0.0:
        value = 0.0  # normalise -0.0
    if significant is None:
        text = repr(value)  # shortest text that reads back as exactly the same float
        # Whole numbers are written like the handout example ("2", not "2.0"). Lossless.
        return text[:-2] if text.endswith(".0") else text
    return f"{value:.{significant}g}"


def exportable_datasets(doc: Document) -> list[Dataset]:
    """Datasets that have at least one point, in explorer order."""
    return [d for d in doc.datasets if d.points]


def excluded_datasets(doc: Document) -> list[str]:
    """Names of datasets left out of the CSV because they have no points (shown to the user)."""
    return [d.name for d in doc.datasets if not d.points]


def export_problem(doc: Document) -> str | None:
    """Why export is unavailable, or None when it is possible."""
    if not exportable_datasets(doc):
        return "Digitize at least one point first."
    if not doc.x_label.strip() or not doc.y_label.strip():
        return "Enter both axis labels first."
    for d in exportable_datasets(doc):
        if any(p.x is None or p.y is None for p in d.points):
            return "Complete the calibration first."
    return None


def build_csv(doc: Document, significant: int | None = None) -> str:
    """Return the CSV text. Raises ExportError when export is not possible."""
    problem = export_problem(doc)
    if problem:
        raise ExportError(problem)
    datasets = exportable_datasets(doc)

    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")

    writer.writerow([cell for d in datasets for cell in (d.name, "")])
    writer.writerow([cell for _ in datasets for cell in (doc.x_label.strip(), doc.y_label.strip())])

    rows = max(len(d.points) for d in datasets)
    for i in range(rows):
        row: list[str] = []
        for d in datasets:
            if i < len(d.points):
                pt = d.points[i]
                row += [format_number(pt.x, significant), format_number(pt.y, significant)]
            else:
                row += ["", ""]
        writer.writerow(row)
    return buffer.getvalue()


def file_name(image_name: str | None) -> str:
    stem = (image_name or "plot").rsplit(".", 1)[0].strip() or "plot"
    safe = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in stem).strip().replace(" ", "_")
    return f"{safe or 'plot'}_plotpoint.csv"
