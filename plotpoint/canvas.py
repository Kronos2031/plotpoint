"""Canvas geometry and click handling (pure Python, no Streamlit).

Three coordinate spaces are involved:

* original  - pixels of the full (oriented) image; where points are stored.
* backdrop  - pixels of the rendered canvas bitmap (BACKDROP_SIZE). The visible
              part of the image (the *view*) is drawn into a card at offset
              (ox, oy) with size (rw, rh), centred on a grey backdrop.
* display   - CSS pixels of the <img> in the browser. The click component
              reports the click position AND the displayed size, so the
              display->backdrop scale is exact whatever the column width,
              browser zoom or device pixel ratio (CSS pixels on both sides).
"""

from __future__ import annotations

from dataclasses import dataclass

BACKDROP_SIZE = (1120, 700)
PADDING = 10
ZOOM_LEVELS = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)
SELECT_TOLERANCE_PX = 9.0  # in backdrop (≈ screen) pixels


@dataclass(frozen=True)
class View:
    """Visible rectangle of the original image (floats, original pixels)."""

    x0: float
    y0: float
    cw: float
    ch: float

    @property
    def centre(self) -> tuple[float, float]:
        return self.x0 + self.cw / 2, self.y0 + self.ch / 2


@dataclass(frozen=True)
class Layout:
    view: View
    bw: int  # backdrop size
    bh: int
    ox: int  # image card offset inside the backdrop
    oy: int
    rw: int  # image card size
    rh: int

    @property
    def sx(self) -> float:  # backdrop pixels per original pixel
        return self.rw / self.view.cw

    @property
    def sy(self) -> float:
        return self.rh / self.view.ch


def make_view(width: int, height: int, zoom: float, centre: tuple[float, float] | None) -> View:
    zoom = max(1.0, float(zoom))
    cw, ch = width / zoom, height / zoom
    cx, cy = centre if centre is not None else (width / 2, height / 2)
    x0 = min(max(cx - cw / 2, 0.0), width - cw)
    y0 = min(max(cy - ch / 2, 0.0), height - ch)
    return View(x0, y0, cw, ch)


def make_layout(view: View, backdrop=BACKDROP_SIZE, padding: int = PADDING) -> Layout:
    bw, bh = backdrop
    scale = min((bw - 2 * padding) / view.cw, (bh - 2 * padding) / view.ch)
    rw = max(1, round(view.cw * scale))
    rh = max(1, round(view.ch * scale))
    return Layout(view, bw, bh, (bw - rw) // 2, (bh - rh) // 2, rw, rh)


def original_to_backdrop(layout: Layout, x: float, y: float) -> tuple[float, float]:
    v = layout.view
    return layout.ox + (x - v.x0) * layout.sx, layout.oy + (y - v.y0) * layout.sy


def backdrop_to_original(layout: Layout, bx: float, by: float) -> tuple[float, float]:
    v = layout.view
    return v.x0 + (bx - layout.ox) / layout.sx, v.y0 + (by - layout.oy) / layout.sy


def display_to_backdrop(layout: Layout, cx: float, cy: float, dw: float, dh: float) -> tuple[float, float]:
    return cx * layout.bw / dw, cy * layout.bh / dh


def inside_image(layout: Layout, bx: float, by: float) -> bool:
    return (layout.ox <= bx <= layout.ox + layout.rw) and (layout.oy <= by <= layout.oy + layout.rh)


@dataclass(frozen=True)
class Click:
    x: float  # original pixels
    y: float
    inside: bool


def parse_click(payload, layout: Layout, last_ts) -> Click | None:
    """Turn a component payload into an original-pixel click.

    Returns None for a missing/duplicate payload (same ``unix_time`` as the last
    processed one), which is what makes repeated Streamlit reruns harmless.
    """
    if not payload or "x" not in payload or payload.get("unix_time") == last_ts:
        return None
    dw, dh = float(payload.get("width") or 0), float(payload.get("height") or 0)
    if dw <= 0 or dh <= 0:
        return None
    bx, by = display_to_backdrop(layout, float(payload["x"]), float(payload["y"]), dw, dh)
    x, y = backdrop_to_original(layout, bx, by)
    return Click(x, y, inside_image(layout, bx, by))


def parse_drag(payload, layout: Layout, last_ts) -> tuple[float, float] | None:
    """Pan delta in original pixels for a click-and-drag payload (or None)."""
    if not payload or "x1" not in payload or payload.get("unix_time") == last_ts:
        return None
    dw, dh = float(payload.get("width") or 0), float(payload.get("height") or 0)
    if dw <= 0 or dh <= 0:
        return None
    b1 = display_to_backdrop(layout, float(payload["x1"]), float(payload["y1"]), dw, dh)
    b2 = display_to_backdrop(layout, float(payload["x2"]), float(payload["y2"]), dw, dh)
    return (b1[0] - b2[0]) / layout.sx, (b1[1] - b2[1]) / layout.sy


def zoom_step(current: float, direction: int) -> float:
    levels = ZOOM_LEVELS
    if direction > 0:
        return next((z for z in levels if z > current + 1e-9), levels[-1])
    return next((z for z in reversed(levels) if z < current - 1e-9), levels[0])
