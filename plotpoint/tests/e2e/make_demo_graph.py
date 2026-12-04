"""Generate the demo spectrum graph used by the browser test and the screenshots.

The geometry is exact and known, so the browser test can click precise pixels
and check the digitized values:

    X axis: 300 nm at pixel x = 130.5, 650 nm at x = 1130.5  (1000 px for 350 nm)
    Y axis: 0.0 AU at pixel y = 700.5,  2.0 AU at y = 100.5   (600 px for 2.0 AU)

(``.5`` = the centre of the pixel the axis line is drawn on.)

Usage:  python tests/e2e/make_demo_graph.py OUTPUT.png [--json OUTPUT.json]
"""

from __future__ import annotations

import json
import math
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 800
X0_PX, X1_PX, X0, X1 = 130, 1130, 300.0, 650.0
Y0_PX, Y1_PX, Y0, Y1 = 700, 100, 0.0, 2.0

SAMPLE_A = [(325, 0.233), (350, 0.4), (375, 0.6), (400, 1.0), (425, 1.35), (450, 1.7), (500, 0.7), (550, 0.3),
            (600, 0.16)]
SAMPLE_B = [(350, 0.2), (400, 0.4), (450, 0.9), (500, 0.5), (550, 0.2), (600, 0.14)]


def to_px(x: float, y: float) -> tuple[float, float]:
    """Pixel-centre coordinates of a data point."""
    return (X0_PX + 0.5 + (x - X0) * (X1_PX - X0_PX) / (X1 - X0),
            Y0_PX + 0.5 + (y - Y0) * (Y1_PX - Y0_PX) / (Y1 - Y0))


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def peak(x: float, centre: float, height: float, width: float, base: float) -> float:
    return base + height * math.exp(-((x - centre) / width) ** 2)


def make() -> Image.Image:
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    small, label = _font(15), _font(19)
    for x in range(300, 651, 50):  # vertical grid + ticks
        px = round(to_px(x, 0)[0] - 0.5)
        d.line((px, Y1_PX, px, Y0_PX), fill=(236, 237, 240))
        d.line((px, Y0_PX, px, Y0_PX + 7), fill=(40, 40, 40), width=1)
        d.text((px, Y0_PX + 12), str(x), fill=(60, 60, 60), font=small, anchor="mt")
    for i in range(0, 6):
        y = i * 0.4
        py = round(to_px(300, y)[1] - 0.5)
        d.line((X0_PX, py, X1_PX, py), fill=(236, 237, 240))
        d.line((X0_PX - 7, py, X0_PX, py), fill=(40, 40, 40), width=1)
        d.text((X0_PX - 12, py), f"{y:.1f}", fill=(60, 60, 60), font=small, anchor="rm")
    d.line((X0_PX, Y1_PX, X0_PX, Y0_PX), fill=(40, 40, 40), width=1)  # axes
    d.line((X0_PX, Y0_PX, X1_PX, Y0_PX), fill=(40, 40, 40), width=1)
    d.text(((X0_PX + X1_PX) / 2, Y0_PX + 48), "Wavelength (nm)", fill=(30, 30, 30), font=label, anchor="mt")
    ylab = Image.new("RGBA", (260, 30), (255, 255, 255, 0))
    ImageDraw.Draw(ylab).text((130, 15), "Absorbance (AU)", fill=(30, 30, 30), font=label, anchor="mm")
    ylab = ylab.rotate(90, expand=True)
    img.paste(ylab, (40, (Y0_PX + Y1_PX) // 2 - 130), ylab)

    curve_a = [to_px(x / 2, peak(x / 2, 450, 1.55, 55, 0.15)) for x in range(600, 1301)]
    curve_b = [to_px(x / 2, peak(x / 2, 460, 0.85, 50, 0.1)) for x in range(600, 1301)]
    d.line(curve_a, fill=(90, 90, 90), width=2)
    for i in range(0, len(curve_b) - 6, 12):
        d.line(curve_b[i:i + 7], fill=(120, 120, 120), width=2)
    for x, y in SAMPLE_A:
        cx, cy = to_px(x, y)
        d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(40, 40, 40))
    for x, y in SAMPLE_B:
        cx, cy = to_px(x, y)
        d.rectangle((cx - 4, cy - 4, cx + 4, cy + 4), fill=(110, 110, 110))
    return img


def geometry() -> dict:
    return {
        "size": [W, H],
        "p1": {"px": list(to_px(300, 0)), "x": "300", "y": "0"},
        "p2": {"px": list(to_px(650, 0)), "x": "650", "y": ""},
        "p3": {"px": list(to_px(300, 2.0)), "x": "", "y": "2.0"},
        "sample_a": [{"x": x, "y": y, "px": list(to_px(x, y))} for x, y in SAMPLE_A],
        "sample_b": [{"x": x, "y": y, "px": list(to_px(x, y))} for x, y in SAMPLE_B],
    }


if __name__ == "__main__":
    out = sys.argv[1]
    make().save(out)
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8") as fh:
            json.dump(geometry(), fh, indent=1)
    print(f"wrote {out}")
