"""Shared test helpers: synthetic graphs with exactly known geometry."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from plotpoint import calibration as cal  # noqa: E402
from plotpoint import model  # noqa: E402


class SyntheticGraph:
    """Ground-truth data->pixel mapping: linearised units scaled, y flipped, rotated."""

    def __init__(self, x_scale=cal.LINEAR, y_scale=cal.LINEAR, angle_deg=0.0,
                 x_range=(0.0, 10.0), y_range=(0.0, 10.0), size=(1200, 800), shear=0.0):
        self.x_scale, self.y_scale = x_scale, y_scale
        self.x_range, self.y_range = x_range, y_range
        self.size = size
        w, h = size
        self.u0, self.u1 = (cal.to_linear(v, x_scale) for v in x_range)
        self.v0, self.v1 = (cal.to_linear(v, y_scale) for v in y_range)
        self.left, self.right, self.top, self.bottom = 0.1 * w, 0.9 * w, 0.1 * h, 0.9 * h
        th = math.radians(angle_deg)
        self.rot = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
        self.shear = shear
        self.centre = np.array([w / 2, h / 2])

    def to_pixel(self, x, y):
        u, v = cal.to_linear(x, self.x_scale), cal.to_linear(y, self.y_scale)
        fx = (u - self.u0) / (self.u1 - self.u0)
        fy = (v - self.v0) / (self.v1 - self.v0)
        local = np.array([self.left + fx * (self.right - self.left) + self.shear * fy * 100,
                          self.bottom - fy * (self.bottom - self.top)])
        p = self.rot @ (local - self.centre) + self.centre
        return float(p[0]), float(p[1])

    def references(self):
        (x0, x1), (y0, y1) = self.x_range, self.y_range
        return [(x0, y0), (x1, y0), (x0, y1)]

    def calibrate(self, doc: model.Document) -> None:
        doc.x_scale, doc.y_scale = self.x_scale, self.y_scale
        for i, (x, y) in enumerate(self.references()):
            px, py = self.to_pixel(x, y)
            doc.refs[i].px, doc.refs[i].py = px, py
        doc.refs[0].x_text, doc.refs[0].y_text = repr(self.x_range[0]), repr(self.y_range[0])
        doc.refs[1].x_text = repr(self.x_range[1])
        doc.refs[2].y_text = repr(self.y_range[1])
        model.refresh_data(doc)


def solve_for(graph: SyntheticGraph):
    pixels = [graph.to_pixel(x, y) for x, y in graph.references()]
    texts = [(repr(x), repr(y)) for x, y in graph.references()]
    return cal.solve(pixels, texts, graph.x_scale, graph.y_scale)
