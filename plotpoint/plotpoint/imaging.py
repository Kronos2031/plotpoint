"""Image decoding and canvas rendering (Pillow + NumPy, no Streamlit).

Decoding pipeline: content sniffing -> frame/page selection -> EXIF
orientation -> colour-mode normalisation to RGB. Rendering composes the
visible part of the image onto the grey canvas backdrop and draws the
calibration and dataset markers at a constant on-screen size.
"""

from __future__ import annotations

import io
import math
import warnings
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from . import theme
from .canvas import Layout

MAX_PIXELS = 50_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

# Pillow format name -> name shown to the user. MPO is how Pillow reports many camera JPEGs.
ACCEPTED_FORMATS = {"PNG": "PNG", "JPEG": "JPEG", "MPO": "JPEG", "GIF": "GIF", "TIFF": "TIFF"}
MULTI_FRAME_FORMATS = {"GIF", "TIFF"}


class ImageLoadError(ValueError):
    """The upload cannot be used; the message is shown to the user."""


@dataclass(frozen=True)
class ImageInfo:
    format: str  # PNG / JPEG / GIF / TIFF
    n_frames: int
    width: int  # after EXIF orientation
    height: int
    mode: str  # original Pillow mode, e.g. "L", "RGB", "I;16"
    byte_size: int
    exif_rotated: bool
    grayscale: bool = False  # decided from the pixels, not the mode (GIFs are always palette mode)

    @property
    def is_grayscale(self) -> bool:
        return self.grayscale


def _is_grayscale_content(rgb: Image.Image) -> bool:
    """True when every pixel has R == G == B (checked on a reduced copy for speed)."""
    factor = max(1, max(rgb.size) // 1024)
    sample = np.asarray(rgb.reduce(factor) if factor > 1 else rgb).astype(np.int16)
    return bool(np.abs(sample[..., 0] - sample[..., 1]).max(initial=0) <= 2
                and np.abs(sample[..., 1] - sample[..., 2]).max(initial=0) <= 2)


def _open(data: bytes) -> Image.Image:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ImageLoadError(
            f"The image is too large (limit {MAX_PIXELS // 1_000_000} megapixels)."
        ) from None
    except UnidentifiedImageError:
        raise ImageLoadError("The file is not a readable image.") from None
    if img.format not in ACCEPTED_FORMATS:
        raise ImageLoadError(
            f"{img.format or 'This'} images are not supported. Use PNG, JPG, GIF or TIFF."
        )
    if img.width * img.height > MAX_PIXELS:
        raise ImageLoadError(f"The image is too large (limit {MAX_PIXELS // 1_000_000} megapixels).")
    return img


def frame_count(img: Image.Image) -> int:
    if img.format in MULTI_FRAME_FORMATS:
        return max(1, int(getattr(img, "n_frames", 1)))
    return 1  # MPO/JPEG: only the primary picture is meaningful


def normalise(img: Image.Image) -> Image.Image:
    """Convert any supported mode to 8-bit RGB for display. Coordinates are unaffected."""
    mode = img.mode
    if mode in ("I", "F") or mode.startswith("I;"):
        # 16/32-bit or float data (scientific TIFFs): stretch the real range to 0..255.
        # A plain convert() would clip everything above 255 to white.
        arr = np.asarray(img, dtype=np.float64)
        finite = arr[np.isfinite(arr)]
        lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
        scaled = np.zeros_like(arr) if hi <= lo else (arr - lo) * (255.0 / (hi - lo))
        scaled = np.nan_to_num(scaled, nan=0.0)
        return Image.fromarray(np.clip(np.rint(scaled), 0, 255).astype(np.uint8), "L").convert("RGB")
    if mode == "1":
        img = img.convert("L")
    if img.mode in ("P", "PA", "LA", "La", "RGBa") or (img.mode == "L" and "transparency" in img.info):
        img = img.convert("RGBA")
    if img.mode == "RGBA":
        # Transparent backgrounds (common in exported plots) are shown on white, not black.
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.getchannel("A"))
        return background
    return img.convert("RGB")


def load_frame(data: bytes, frame: int = 0) -> tuple[Image.Image, ImageInfo]:
    """Decode one frame/page as RGB plus its metadata. Raises ImageLoadError."""
    img = _open(data)
    fmt = img.format
    count = frame_count(img)
    if not 0 <= frame < count:
        raise ImageLoadError(f"Frame {frame + 1} does not exist (the file has {count}).")
    try:
        if frame:
            img.seek(frame)
        img.load()
        mode = img.mode
        oriented = ImageOps.exif_transpose(img)
        rotated = oriented.size != img.size or _orientation(img) not in (None, 1)
        rgb = normalise(oriented)
    except (OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageLoadError(f"The image could not be decoded ({exc}).") from None
    info = ImageInfo(
        format=ACCEPTED_FORMATS[fmt], n_frames=count, width=rgb.width, height=rgb.height,
        mode=mode, byte_size=len(data), exif_rotated=rotated,
        grayscale=_is_grayscale_content(rgb),
    )
    return rgb, info


def _orientation(img: Image.Image):
    try:
        return img.getexif().get(0x0112)
    except Exception:  # malformed EXIF must never block loading
        return None


def describe(info: ImageInfo) -> str:
    """One-line summary for the project explorer, e.g. '1200 × 800 · PNG · 342 KB'."""
    parts = [f"{info.width} × {info.height}", info.format, human_size(info.byte_size)]
    if info.is_grayscale:
        parts.append("grayscale")
    if info.mode.startswith("I;16") or info.mode in ("I", "F"):
        parts.append("16/32-bit" if info.mode != "F" else "float")
    if info.exif_rotated:
        parts.append("EXIF-rotated")
    return " · ".join(parts)


PNG_BUDGET_BYTES = 600 * 1024  # above this the canvas is sent as JPEG (see PROJECT_RECORD R3)


def display_format(base: Image.Image) -> str:
    """Choose how the canvas bitmap is sent to the browser on every rerun.

    Line plots compress to a few tens of KB as PNG (lossless, crisp lines). Photographic
    scans can exceed 2 MB per click as PNG; those are sent as high-quality JPEG instead.
    Call on the marker-free base bitmap and cache the answer: it does not change with markers.
    """
    buffer = io.BytesIO()
    base.save(buffer, "PNG", compress_level=1)
    return "PNG" if buffer.tell() <= PNG_BUDGET_BYTES else "JPEG"


def human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


# --------------------------------------------------------------------------- rendering
def render_base(image: Image.Image, layout: Layout) -> Image.Image:
    """Backdrop with the visible part of the image (no markers). Cache this."""
    canvas = Image.new("RGB", (layout.bw, layout.bh), theme.CANVAS_BG)
    v = layout.view
    scale = layout.sx
    if scale >= 4:
        resample = Image.Resampling.NEAREST  # show true pixels when zoomed in
    elif scale < 1:
        resample = Image.Resampling.LANCZOS
    else:
        resample = Image.Resampling.BICUBIC
    visible = image.resize((layout.rw, layout.rh), resample, box=(v.x0, v.y0, v.x0 + v.cw, v.y0 + v.ch))
    canvas.paste(visible, (layout.ox, layout.oy))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        (layout.ox - 1, layout.oy - 1, layout.ox + layout.rw, layout.oy + layout.rh),
        outline=theme.CANVAS_BORDER,
    )
    return canvas


@dataclass(frozen=True)
class MarkerSpec:
    bx: float  # backdrop pixel coordinates
    by: float
    shape: str
    color: str
    selected: bool = False


@dataclass(frozen=True)
class ReferenceSpec:
    bx: float
    by: float
    label: str


_FONT_CACHE: dict[int, ImageFont.ImageFont] = {}


def _font(size: int):
    if size not in _FONT_CACHE:
        try:
            _FONT_CACHE[size] = ImageFont.load_default(size=size)
        except TypeError:  # very old Pillow without sized default font
            _FONT_CACHE[size] = ImageFont.load_default()
    return _FONT_CACHE[size]


def _shape_points(shape: str, x: float, y: float, r: float):
    if shape == "square":
        return [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
    if shape == "diamond":
        r *= 1.25
        return [(x, y - r), (x + r, y), (x, y + r), (x - r, y)]
    if shape == "triangle_up":
        r *= 1.2
        return [(x, y - r), (x + r, y + 0.8 * r), (x - r, y + 0.8 * r)]
    if shape == "triangle_down":
        r *= 1.2
        return [(x, y + r), (x + r, y - 0.8 * r), (x - r, y - 0.8 * r)]
    return []


def _draw_marker(draw: ImageDraw.ImageDraw, m: MarkerSpec, r: float = 5.0) -> None:
    x, y = m.bx, m.by
    if m.selected:
        draw.ellipse((x - 11, y - 11, x + 11, y + 11), outline="white", width=4)
        draw.ellipse((x - 11, y - 11, x + 11, y + 11), outline=theme.CHARCOAL, width=2)
    for colour, width in (("white", 4), (m.color, 2)):  # white under-stroke for contrast
        if m.shape == "circle":
            draw.ellipse((x - r, y - r, x + r, y + r), outline=colour, width=width)
        elif m.shape == "cross":
            draw.line((x - r, y - r, x + r, y + r), fill=colour, width=width)
            draw.line((x - r, y + r, x + r, y - r), fill=colour, width=width)
        else:
            pts = _shape_points(m.shape, x, y, r)
            draw.line(pts + [pts[0]], fill=colour, width=width, joint="curve")
    draw.ellipse((x - 1.2, y - 1.2, x + 1.2, y + 1.2), fill=m.color)  # exact location dot


def _dashed(draw, start, end, colour, dash=3, gap=2):
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1)
    pos = 0.0
    while pos < length:
        a, b = pos / length, min(pos + dash, length) / length
        draw.line((x1 + (x2 - x1) * a, y1 + (y2 - y1) * a, x1 + (x2 - x1) * b, y1 + (y2 - y1) * b),
                  fill=colour, width=1)
        pos += dash + gap


def _draw_reference(draw: ImageDraw.ImageDraw, ref: ReferenceSpec) -> None:
    x, y = ref.bx, ref.by
    _dashed(draw, (x - 12, y), (x + 12, y), theme.CALIBRATION)
    _dashed(draw, (x, y - 12), (x, y + 12), theme.CALIBRATION)
    draw.polygon([(x, y), (x - 6, y + 11), (x + 6, y + 11)], fill=theme.CALIBRATION, outline=theme.CALIBRATION_DARK)
    font = _font(12)
    tx, ty = x + 8, y - 18
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        draw.text((tx + dx, ty + dy), ref.label, fill="white", font=font)
    draw.text((tx, ty), ref.label, fill=theme.CALIBRATION_DARK, font=font)


def draw_overlay(base: Image.Image, markers, references) -> Image.Image:
    """Return a copy of ``base`` with markers drawn (selected markers last, on top)."""
    out = base.copy()
    draw = ImageDraw.Draw(out)
    for m in sorted(markers, key=lambda m: m.selected):
        _draw_marker(draw, m)
    for ref in references:
        _draw_reference(draw, ref)
    return out
