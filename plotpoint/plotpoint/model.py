"""Project data model (pure Python, no Streamlit).

A ``Document`` is everything that Undo/Redo restores: axis settings,
calibration references and every dataset with its points. UI-only state
(active tool, zoom, selection) lives elsewhere (``state.UIState``).

Invariants
----------
* Dataset and point IDs come from monotonically increasing counters and are
  never reused, so they stay stable across deletions, undo and redo.
* A point's pixel position (original-image pixels) is its ground truth.
  ``x``/``y`` hold its data coordinates under the current calibration, or
  ``None`` while the calibration is incomplete/invalid. Every function that
  changes the calibration calls :func:`refresh_data`.
* Colour and marker shape are assigned once when a dataset is created.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import calibration as cal

# Design-system dataset palette and marker shapes (Design System artboard, section 1 and 4).
PALETTE = ("#3574C4", "#C0392B", "#27AE60", "#8E44AD", "#E67E22", "#16A085")
MARKERS = ("circle", "square", "diamond", "triangle_up", "triangle_down", "cross")
MARKER_GLYPHS = {
    "circle": "●",
    "square": "■",
    "diamond": "◆",
    "triangle_up": "▲",
    "triangle_down": "▼",
    "cross": "✖",
}
MAX_NAME_LENGTH = 60


class ModelError(ValueError):
    """A user action that cannot be applied; the message is shown to the user."""


@dataclass
class Point:
    id: int
    px: float
    py: float
    x: float | None = None
    y: float | None = None


@dataclass
class Dataset:
    id: int
    name: str
    color: str
    marker: str
    visible: bool = True
    points: list[Point] = field(default_factory=list)


@dataclass
class Reference:
    """One calibration reference: where it was clicked and the values typed for it."""

    px: float | None = None
    py: float | None = None
    x_text: str = ""
    y_text: str = ""

    @property
    def placed(self) -> bool:
        return self.px is not None and self.py is not None


@dataclass
class Document:
    x_label: str = "X"
    y_label: str = "Y"
    x_scale: str = cal.LINEAR
    y_scale: str = cal.LINEAR
    refs: list[Reference] = field(default_factory=lambda: [Reference() for _ in range(3)])
    datasets: list[Dataset] = field(default_factory=list)
    next_dataset_id: int = 1
    next_point_id: int = 1


# --------------------------------------------------------------------------- creation
def new_document() -> Document:
    doc = Document()
    add_dataset(doc)
    return doc


def _style_combinations():
    # 36 unique (colour, marker) pairs; the first six follow the design (blue circle, red square, ...).
    for rotation in range(len(MARKERS)):
        for i, colour in enumerate(PALETTE):
            yield colour, MARKERS[(i + rotation) % len(MARKERS)]


def _next_style(doc: Document) -> tuple[str, str]:
    """First free (colour, marker) pair, preferring a colour no live dataset uses."""
    combos = list(_style_combinations())
    used_colours = {d.color.upper() for d in doc.datasets}
    used_pairs = {(d.color.upper(), d.marker) for d in doc.datasets}
    for c, m in combos:
        if c.upper() not in used_colours and (c.upper(), m) not in used_pairs:
            return c, m
    for c, m in combos:
        if (c.upper(), m) not in used_pairs:
            return c, m
    return combos[len(doc.datasets) % len(combos)]


def _default_name(doc: Document) -> str:
    taken = {d.name.casefold() for d in doc.datasets}
    n = 1
    while f"dataset {n}" in taken:
        n += 1
    return f"Dataset {n}"


def validate_name(doc: Document, name: str, exclude_id: int | None = None) -> str:
    cleaned = " ".join((name or "").split())
    if not cleaned:
        raise ModelError("Dataset name cannot be empty.")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise ModelError(f"Dataset name must be at most {MAX_NAME_LENGTH} characters.")
    for d in doc.datasets:
        if d.id != exclude_id and d.name.casefold() == cleaned.casefold():
            raise ModelError(f"A dataset named '{d.name}' already exists.")
    return cleaned


# --------------------------------------------------------------------------- datasets
def get_dataset(doc: Document, dataset_id: int) -> Dataset:
    for d in doc.datasets:
        if d.id == dataset_id:
            return d
    raise ModelError("That dataset no longer exists.")


def add_dataset(doc: Document, name: str | None = None) -> Dataset:
    final = validate_name(doc, name) if name is not None else _default_name(doc)
    colour, marker = _next_style(doc)
    ds = Dataset(id=doc.next_dataset_id, name=final, color=colour, marker=marker)
    doc.next_dataset_id += 1
    doc.datasets.append(ds)
    return ds


def rename_dataset(doc: Document, dataset_id: int, name: str) -> None:
    ds = get_dataset(doc, dataset_id)
    ds.name = validate_name(doc, name, exclude_id=dataset_id)


def set_dataset_color(doc: Document, dataset_id: int, colour: str) -> None:
    get_dataset(doc, dataset_id).color = colour.upper()


def set_dataset_visible(doc: Document, dataset_id: int, visible: bool) -> None:
    get_dataset(doc, dataset_id).visible = bool(visible)


def delete_dataset(doc: Document, dataset_id: int) -> None:
    ds = get_dataset(doc, dataset_id)
    doc.datasets.remove(ds)


def clear_dataset(doc: Document, dataset_id: int) -> None:
    get_dataset(doc, dataset_id).points.clear()


# --------------------------------------------------------------------------- calibration
def calibration(doc: Document) -> cal.CalibrationResult:
    pixels = [(r.px, r.py) if r.placed else None for r in doc.refs]
    texts = [(r.x_text, r.y_text) for r in doc.refs]
    return cal.solve(pixels, texts, doc.x_scale, doc.y_scale)


def refresh_data(doc: Document) -> cal.CalibrationResult:
    """Recompute every point's data coordinates from its pixel position."""
    result = calibration(doc)
    for ds in doc.datasets:
        for pt in ds.points:
            if result.valid:
                pt.x, pt.y = result.transform.pixel_to_data(pt.px, pt.py)
            else:
                pt.x = pt.y = None
    return result


def next_reference_index(doc: Document) -> int | None:
    for i, r in enumerate(doc.refs):
        if not r.placed:
            return i
    return None


def place_reference(doc: Document, index: int, px: float, py: float) -> None:
    doc.refs[index].px, doc.refs[index].py = float(px), float(py)
    refresh_data(doc)


def clear_reference(doc: Document, index: int) -> None:
    doc.refs[index].px = doc.refs[index].py = None
    refresh_data(doc)


def set_reference_text(doc: Document, index: int, axis: str, text: str) -> None:
    if axis == "x":
        doc.refs[index].x_text = text.strip()
    else:
        doc.refs[index].y_text = text.strip()
    refresh_data(doc)


def set_scale(doc: Document, axis: str, scale: str) -> None:
    if scale not in cal.SCALES:
        raise ModelError(f"Unknown axis scale '{scale}'.")
    if axis == "x":
        doc.x_scale = scale
    else:
        doc.y_scale = scale
    refresh_data(doc)


# --------------------------------------------------------------------------- points
def add_point(doc: Document, dataset_id: int, px: float, py: float) -> Point:
    ds = get_dataset(doc, dataset_id)
    result = calibration(doc)
    if not result.valid:
        raise ModelError("Complete the calibration before digitizing points.")
    x, y = result.transform.pixel_to_data(px, py)
    pt = Point(id=doc.next_point_id, px=float(px), py=float(py), x=x, y=y)
    doc.next_point_id += 1
    ds.points.append(pt)
    return pt


def delete_points(doc: Document, dataset_id: int, point_ids) -> int:
    ds = get_dataset(doc, dataset_id)
    ids = set(point_ids)
    before = len(ds.points)
    ds.points = [p for p in ds.points if p.id not in ids]
    return before - len(ds.points)


def find_point(doc: Document, point_id: int) -> tuple[Dataset, Point] | None:
    for ds in doc.datasets:
        for pt in ds.points:
            if pt.id == point_id:
                return ds, pt
    return None


def set_point_data(
    doc: Document,
    dataset_id: int,
    point_id: int,
    x: float,
    y: float,
    image_size: tuple[int, int],
) -> None:
    """Set a point's data coordinates (editable table) and move its pixel via the inverse transform.

    The typed values are stored exactly so they display exactly as entered.
    Raises ModelError if the values are invalid or the point would land far outside the image.
    """
    result = calibration(doc)
    if not result.valid:
        raise ModelError("Complete the calibration before editing coordinates.")
    for name, value in (("X", x), ("Y", y)):
        if value is None or not math.isfinite(value):
            raise ModelError(f"{name} must be a finite number.")
    try:
        px, py = result.transform.data_to_pixel(x, y)
    except ValueError as exc:
        raise ModelError(f"Logarithmic axis: {exc}.") from None
    width, height = image_size
    margin_x, margin_y = 0.25 * width, 0.25 * height
    if not (-margin_x <= px <= width + margin_x and -margin_y <= py <= height + margin_y):
        raise ModelError(f"({x:g}, {y:g}) lies far outside the image.")
    ds = get_dataset(doc, dataset_id)
    for pt in ds.points:
        if pt.id == point_id:
            pt.px, pt.py, pt.x, pt.y = px, py, float(x), float(y)
            return
    raise ModelError("That point no longer exists.")


def nearest_point(
    doc: Document, px: float, py: float, max_distance: float
) -> tuple[Dataset, Point] | None:
    """Closest visible point to (px, py) within ``max_distance`` original pixels."""
    best = None
    best_d = max_distance
    for ds in doc.datasets:
        if not ds.visible:
            continue
        for pt in ds.points:
            d = math.hypot(pt.px - px, pt.py - py)
            if d <= best_d:
                best, best_d = (ds, pt), d
    return best


def total_points(doc: Document) -> int:
    return sum(len(d.points) for d in doc.datasets)
