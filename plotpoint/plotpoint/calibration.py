"""Axis calibration mathematics (pure Python + NumPy, no Streamlit).

Coordinate conventions
----------------------
* Pixel space ``(px, py)``: continuous coordinates in the ORIGINAL (EXIF-oriented)
  image. ``px`` grows to the right, ``py`` grows DOWNWARDS. Pixel ``(i, j)``
  covers ``[i, i+1) x [j, j+1)``.
* Data space ``(x, y)``: the values printed on the graph's axes.
* Linearised space ``(u, v)``: ``u = x`` on a linear axis or ``u = log10(x)`` on
  a logarithmic axis (same for ``v`` / ``y``). In this space both axes are
  linear, so the relation to pixels is affine.

Model
-----
Three reference points with known values give six equations for the six
unknowns of an affine map::

    [u, v] = A @ [px, py] + t          (pixel -> data, A is 2x2, t is 2)
    [px, py] = A^-1 @ ([u, v] - t)     (data -> pixel, used by the editable table)

The affine map absorbs translation, scale, rotation, shear and the fact that
image ``py`` grows downwards while data ``y`` grows upwards, so no manual axis
flipping is needed. It cannot represent perspective distortion (see README).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

LINEAR = "linear"
LOG = "log10"
SCALES = (LINEAR, LOG)

REF_LABELS = ("P1 Origin", "P2 X-ref", "P3 Y-ref")

MIN_REF_SEPARATION_PX = 5.0  # references closer than this are rejected
MIN_REF_ANGLE_DEG = 10.0  # angle at P1 between P1->P2 and P1->P3
PERPENDICULAR_TOLERANCE_DEG = 5.0  # warn when axes deviate more than this from 90 degrees


def to_linear(value: float, scale: str) -> float:
    """Map a data value to linearised space. Raises ValueError for log of value <= 0."""
    if scale == LOG:
        if not value > 0:
            raise ValueError("logarithmic axis values must be greater than 0")
        return math.log10(value)
    return float(value)


def from_linear(value: float, scale: str) -> float:
    """Inverse of :func:`to_linear`."""
    if scale == LOG:
        return float(10.0**value)
    return float(value)


def parse_number(text: str) -> float:
    """Parse user-typed numeric text such as ``"325"``, ``"-1.5"`` or ``"1e-3"``.

    Raises ValueError with a short reason when the text is blank or not a finite number.
    """
    cleaned = (text or "").strip().replace("−", "-")  # accept the Unicode minus sign
    if not cleaned:
        raise ValueError("value is empty")
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError(f"'{text.strip()}' is not a number") from None
    if not math.isfinite(value):
        raise ValueError("value must be finite")
    return value


@dataclass(frozen=True)
class Transform:
    """A solved pixel <-> data mapping."""

    A: tuple  # 2x2 as nested tuples (kept immutable/hashable)
    t: tuple  # length-2
    x_scale: str
    y_scale: str

    def pixel_to_data(self, px: float, py: float) -> tuple[float, float]:
        a = np.asarray(self.A, dtype=float)
        u, v = a @ np.array([px, py], dtype=float) + np.asarray(self.t, dtype=float)
        return from_linear(float(u), self.x_scale), from_linear(float(v), self.y_scale)

    def data_to_pixel(self, x: float, y: float) -> tuple[float, float]:
        """Inverse mapping. Raises ValueError if a log-axis value is <= 0."""
        q = np.array([to_linear(x, self.x_scale), to_linear(y, self.y_scale)], dtype=float)
        p = np.linalg.solve(np.asarray(self.A, dtype=float), q - np.asarray(self.t, dtype=float))
        return float(p[0]), float(p[1])

    def axis_directions(self) -> tuple[np.ndarray, np.ndarray]:
        """Pixel-space vectors of one linearised unit along the data X and Y axes."""
        basis = np.linalg.inv(np.asarray(self.A, dtype=float))
        return basis[:, 0], basis[:, 1]


@dataclass
class CalibrationResult:
    transform: Transform | None
    placed: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.transform is not None and not self.errors

    @property
    def complete_geometry(self) -> bool:
        return self.placed == 3


def _angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    cosine = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def _looks_like_exponents(values: list[float]) -> bool:
    distinct = sorted(set(values))
    if len(distinct) < 2 or any(v != int(v) or v > 6 for v in distinct):
        return False
    return all(b - a == 1 for a, b in zip(distinct, distinct[1:]))


def solve(
    pixels: list[tuple[float, float] | None],
    texts: list[tuple[str, str]],
    x_scale: str,
    y_scale: str,
) -> CalibrationResult:
    """Validate the three references and solve the affine transform.

    ``pixels[i]`` is the placed pixel of reference i (or None). ``texts[i]`` is
    the (x_text, y_text) typed for reference i. A blank P2 Y inherits P1 Y and a
    blank P3 X inherits P1 X (the usual axis-aligned case).
    """
    placed = sum(p is not None for p in pixels)
    result = CalibrationResult(transform=None, placed=placed)

    if placed < 3:
        nxt = next(i for i, p in enumerate(pixels) if p is None)
        where = ("the axis origin", "a labelled tick on the X axis", "a labelled tick on the Y axis")[nxt]
        result.errors.append(f"Click {where} to place {REF_LABELS[nxt]}.")
        return result

    # ---- parse the six values (with inheritance for the axis-aligned case)
    effective = [list(t) for t in texts]
    if not effective[1][1].strip():
        effective[1][1] = effective[0][1]
    if not effective[2][0].strip():
        effective[2][0] = effective[0][0]

    values: list[list[float | None]] = [[None, None] for _ in range(3)]
    for i in range(3):
        for j, axis in enumerate("XY"):
            try:
                values[i][j] = parse_number(effective[i][j])
            except ValueError as exc:
                result.errors.append(f"{REF_LABELS[i]} {axis}: {exc}.")
    if result.errors:
        return result

    # ---- logarithmic domain
    for j, (axis, scale) in enumerate((("X", x_scale), ("Y", y_scale))):
        if scale == LOG:
            for i in range(3):
                if not values[i][j] > 0:
                    result.errors.append(
                        f"{axis} axis is logarithmic: {REF_LABELS[i]} {axis} must be greater than 0 "
                        f"(got {values[i][j]:g})."
                    )
            if _looks_like_exponents([values[i][j] for i in range(3)]):
                result.warnings.append(
                    f"{axis} axis is logarithmic: enter the values printed on the axis "
                    f"(e.g. 10, 100), not exponents."
                )
    if result.errors:
        return result

    # ---- pixel geometry
    p = np.array(pixels, dtype=float)
    for i in range(3):
        for k in range(i + 1, 3):
            if np.linalg.norm(p[i] - p[k]) < MIN_REF_SEPARATION_PX:
                result.errors.append(f"{REF_LABELS[k]} is too close to {REF_LABELS[i]}.")
    if result.errors:
        return result
    angle = _angle_deg(p[1] - p[0], p[2] - p[0])
    if min(angle, 180.0 - angle) < MIN_REF_ANGLE_DEG:
        result.errors.append(
            "The three references are almost in a straight line. Place P2 on the X axis and P3 on the Y axis."
        )
        return result

    # ---- data geometry (in linearised space)
    q = np.array(
        [[to_linear(values[i][0], x_scale), to_linear(values[i][1], y_scale)] for i in range(3)],
        dtype=float,
    )
    d1, d2 = q[1] - q[0], q[2] - q[0]
    det = d1[0] * d2[1] - d1[1] * d2[0]
    norm = (abs(d1[0]) + abs(d1[1])) * (abs(d2[0]) + abs(d2[1]))
    if norm == 0 or abs(det) <= 1e-12 * norm:
        if d1[0] == 0:
            result.errors.append("P2 X must differ from P1 X.")
        elif d2[1] == 0:
            result.errors.append("P3 Y must differ from P1 Y.")
        else:
            result.errors.append("The reference values do not span two dimensions.")
        return result

    # ---- solve [px py 1] @ C = [u v]
    m = np.column_stack([p, np.ones(3)])
    try:
        c = np.linalg.solve(m, q)
    except np.linalg.LinAlgError:
        result.errors.append("The calibration could not be solved; re-place the references.")
        return result
    a = c[:2].T
    t = c[2]
    transform = Transform(
        A=tuple(map(tuple, a.tolist())), t=tuple(t.tolist()), x_scale=x_scale, y_scale=y_scale
    )

    # ---- warnings (non-blocking)
    ex, ey = transform.axis_directions()
    axes_angle = _angle_deg(ex, ey)
    if abs(axes_angle - 90.0) > PERPENDICULAR_TOLERANCE_DEG:
        result.warnings.append(
            f"The axes are {abs(axes_angle - 90.0):.0f}° from perpendicular. "
            "Check P2 and P3 placement (fine for genuinely skewed scans)."
        )
    if ex[0] < 0 and abs(ex[0]) > abs(ex[1]):
        result.warnings.append("X increases to the left. Check P2's position and value.")
    if ey[1] > 0 and abs(ey[1]) > abs(ey[0]):
        result.warnings.append("Y increases downwards. Check P3's position and value.")

    result.transform = transform
    return result
