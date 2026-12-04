"""End-to-end calibration on real rotated raster images.

A graph image is drawn with coloured reference dots (P1 red, P2 green, P3 blue)
and magenta data dots at known data values. The image is rotated with Pillow
(bicubic resampling, like a skewed scan), saved and decoded through the real
image pipeline. Dot centres are then located by image analysis, the
calibration is solved from the located references, and every data dot must be
recovered within 0.5 % of the axis span (in linearised units).
"""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from plotpoint import calibration as cal
from plotpoint import imaging

W, H = 1000, 700
LEFT, RIGHT, TOP, BOTTOM = 120, 900, 80, 600
REF_COLOURS = [(255, 0, 0), (0, 170, 0), (0, 0, 255)]
DATA_COLOUR = (200, 0, 200)

CONFIGS = {
    "linear/linear": (cal.LINEAR, cal.LINEAR, (300.0, 650.0), (0.0, 2.0),
                      [(325.0, 0.233), (450.0, 1.6), (612.5, 1.95), (500.0, 0.8)]),
    "linear/log": (cal.LINEAR, cal.LOG, (0.0, 10.0), (1.0, 1e4),
                   [(2.5, 3.7), (9.1, 8800.0), (5.0, 100.0)]),
    "log/linear": (cal.LOG, cal.LINEAR, (10.0, 1e5), (-40.0, 40.0),
                   [(15.0, -12.5), (7.7e4, 39.0), (1e3, 0.0)]),
    "log/log": (cal.LOG, cal.LOG, (1e-3, 1e3), (1e-2, 1e2),
                [(2e-3, 0.05), (640.0, 75.0), (1.0, 1.0)]),
}


def _local_pixel(x, y, xs, ys, xr, yr):
    u0, u1 = (cal.to_linear(v, xs) for v in xr)
    v0, v1 = (cal.to_linear(v, ys) for v in yr)
    fx = (cal.to_linear(x, xs) - u0) / (u1 - u0)
    fy = (cal.to_linear(y, ys) - v0) / (v1 - v0)
    return LEFT + fx * (RIGHT - LEFT), BOTTOM - fy * (BOTTOM - TOP)


def _draw_graph(config) -> Image.Image:
    xs, ys, xr, yr, samples = CONFIGS[config]
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.line((LEFT, BOTTOM, RIGHT, BOTTOM), fill=(60, 60, 60), width=1)  # axes, like a real plot
    d.line((LEFT, TOP, LEFT, BOTTOM), fill=(60, 60, 60), width=1)
    refs = [(xr[0], yr[0]), (xr[1], yr[0]), (xr[0], yr[1])]
    for (x, y), colour in zip(refs, REF_COLOURS):
        px, py = _local_pixel(x, y, xs, ys, xr, yr)
        d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=colour)
    for x, y in samples:
        px, py = _local_pixel(x, y, xs, ys, xr, yr)
        d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=DATA_COLOUR)
    return img


def _blobs(rgb: np.ndarray, colour) -> list[tuple[float, float]]:
    """Weighted centroids of connected regions close to ``colour``."""
    a = rgb.astype(float)
    target = np.array(colour, dtype=float)
    distance = np.sqrt(((a - target) ** 2).sum(axis=2))
    weight = np.clip(1.0 - distance / 160.0, 0, 1)
    mask = weight > 0.35
    seen = np.zeros_like(mask)
    centres = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        stack, pixels = [(sy, sx)], []
        seen[sy, sx] = True
        while stack:
            y, x = stack.pop()
            pixels.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pixels) < 15:
            continue
        ys, xs = np.array(pixels).T
        w = weight[ys, xs]
        # +0.5: pixel (i, j) has its centre at (i + 0.5, j + 0.5) in PlotPoint's coordinate convention
        centres.append((float((xs * w).sum() / w.sum()) + 0.5, float((ys * w).sum() / w.sum()) + 0.5))
    return centres


@pytest.mark.parametrize("angle", [0.0, 4.0, -7.0, 12.0])
@pytest.mark.parametrize("config", list(CONFIGS))
@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_calibrate_rotated_raster(config, angle, fmt):
    xs, ys, xr, yr, samples = CONFIGS[config]
    rotated = _draw_graph(config).rotate(angle, resample=Image.Resampling.BICUBIC, expand=True,
                                         fillcolor="white")
    buf = io.BytesIO()
    rotated.save(buf, fmt, **({"quality": 95} if fmt == "JPEG" else {}))
    decoded, info = imaging.load_frame(buf.getvalue())  # through the real pipeline
    rgb = np.asarray(decoded)

    refs = []
    for colour in REF_COLOURS:
        found = _blobs(rgb, colour)
        assert len(found) == 1, f"expected one {colour} reference dot, found {len(found)}"
        refs.append(found[0])
    texts = [(repr(xr[0]), repr(yr[0])), (repr(xr[1]), ""), ("", repr(yr[1]))]
    result = cal.solve(refs, texts, xs, ys)
    assert result.valid, result.errors

    data = _blobs(rgb, DATA_COLOUR)
    assert len(data) == len(samples)
    recovered = [result.transform.pixel_to_data(px, py) for px, py in data]
    span_u = abs(cal.to_linear(xr[1], xs) - cal.to_linear(xr[0], xs))
    span_v = abs(cal.to_linear(yr[1], ys) - cal.to_linear(yr[0], ys))
    for x, y in samples:
        best = min(recovered, key=lambda p: abs(cal.to_linear(p[0], xs) - cal.to_linear(x, xs)) / span_u
                   + abs(cal.to_linear(p[1], ys) - cal.to_linear(y, ys)) / span_v)
        du = abs(cal.to_linear(best[0], xs) - cal.to_linear(x, xs)) / span_u
        dv = abs(cal.to_linear(best[1], ys) - cal.to_linear(y, ys)) / span_v
        assert du < 0.005 and dv < 0.005, f"{config} {angle}°: ({x}, {y}) recovered as {best}"
        # inverse transform puts the marker back on the detected dot
        bx, by = result.transform.data_to_pixel(*best)
        assert min(np.hypot(bx - px, by - py) for px, py in data) < 1e-6
