"""M1 technical prototype: image canvas built on streamlit-image-coordinates.

Purpose: prove, in a real browser, that the chosen click component
  1. returns accurate ORIGINAL-image pixel coordinates,
  2. stays accurate when the displayed image is resized,
  3. never duplicates points across Streamlit reruns (when used correctly),
  4. supports zoom and pan,
  5. works with the pinned Streamlit version.

Run it on its own (it is not part of the application page):
    streamlit run prototype/canvas_prototype.py --server.port 8599
    node tests/e2e/canvas_e2e.js http://localhost:8599

It uses the same tested geometry/rendering modules the final app will use
(plotpoint.canvas, plotpoint.imaging). A JSON debug panel exposes the layout,
the last raw payload and all recorded points so automated browser tests
(tests/e2e/canvas_e2e.js) can check accuracy numerically.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `streamlit run prototype/canvas_prototype.py` from the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from PIL import Image, ImageDraw  # noqa: E402
from streamlit_image_coordinates import streamlit_image_coordinates  # noqa: E402

from plotpoint import canvas, imaging  # noqa: E402

IMAGE_SIZE = (1200, 800)
# Known targets in original-image pixel coordinates (centre of the drawn crosshair).
TARGETS = [(150.5, 120.5), (600.5, 400.5), (1050.5, 700.5), (333.5, 777.5), (1190.5, 10.5)]
KEY = "proto_canvas"


@st.cache_resource
def test_image() -> Image.Image:
    img = Image.new("RGB", IMAGE_SIZE, "white")
    d = ImageDraw.Draw(img)
    for x in range(0, IMAGE_SIZE[0], 50):
        d.line((x, 0, x, IMAGE_SIZE[1]), fill=(235, 235, 238))
    for y in range(0, IMAGE_SIZE[1], 50):
        d.line((0, y, IMAGE_SIZE[0], y), fill=(235, 235, 238))
    for i, (tx, ty) in enumerate(TARGETS):
        cx, cy = int(tx), int(ty)  # target pixel (cx, cy) has centre (cx + 0.5, cy + 0.5)
        d.line((cx - 15, cy, cx + 15, cy), fill=(0, 0, 0))
        d.line((cx, cy - 15, cx, cy + 15), fill=(0, 0, 0))
        d.text((cx + 6, cy + 4), f"T{i + 1}", fill=(0, 0, 0))
    return img


def _state():
    ss = st.session_state
    ss.setdefault("proto_points", [])
    ss.setdefault("proto_last_ts", None)
    ss.setdefault("proto_zoom", 1.0)
    ss.setdefault("proto_centre", None)
    ss.setdefault("proto_runs", 0)
    ss.setdefault("proto_last_payload", None)
    return ss


def _layout(ss) -> canvas.Layout:
    view = canvas.make_view(*IMAGE_SIZE, ss.proto_zoom, ss.proto_centre)
    return canvas.make_layout(view)


def _on_canvas() -> None:
    """SAFE pattern: runs once per new component value, before the script body; ts-guarded."""
    ss = st.session_state
    payload = ss.get(KEY)
    ss.proto_last_payload = payload
    if ss.get("proto_mode") != "safe" or not payload:
        return
    layout = _layout(ss)
    if ss.get("proto_tool") == "pan":
        delta = canvas.parse_drag(payload, layout, ss.proto_last_ts)
        if delta is not None:
            ss.proto_last_ts = payload["unix_time"]
            cx, cy = layout.view.centre
            ss.proto_centre = (cx + delta[0], cy + delta[1])
        return
    click = canvas.parse_click(payload, layout, ss.proto_last_ts)
    if click is None:
        return
    ss.proto_last_ts = payload["unix_time"]
    if click.inside:
        ss.proto_points.append([click.x, click.y])


def _zoom(direction: int) -> None:
    ss = st.session_state
    centre = _layout(ss).view.centre
    ss.proto_zoom = canvas.zoom_step(ss.proto_zoom, direction)
    ss.proto_centre = None if ss.proto_zoom == 1.0 else centre


def _fit() -> None:
    st.session_state.proto_zoom, st.session_state.proto_centre = 1.0, None


def _clear() -> None:
    st.session_state.proto_points = []


def run() -> None:
    ss = _state()
    ss.proto_runs += 1

    st.markdown("### PlotPoint — M1 canvas prototype")
    st.caption("Click the crosshair targets T1–T5. Clicks are converted to original-image pixels. "
               "Targets are at the pixel centres listed in the debug panel.")

    c1, c2, c3, c4 = st.columns([2, 2, 3, 3])
    with c1:
        st.radio("Click handling", ["safe", "naive"], key="proto_mode", horizontal=True,
                 help="safe = callback + timestamp guard (planned design). "
                      "naive = add the returned value in the script body (demonstrates the duplicate bug).")
    with c2:
        st.radio("Tool", ["click", "pan"], key="proto_tool", horizontal=True)
    with c3:
        b = st.columns(5)
        b[0].button("Zoom −", key="zoom_out", on_click=_zoom, args=(-1,))
        b[1].button("Zoom +", key="zoom_in", on_click=_zoom, args=(1,))
        b[2].button("Fit", key="zoom_fit", on_click=_fit)
        b[3].button("Rerun", key="rerun_btn", help="Triggers a plain rerun; must not add points.")
        b[4].button("Clear", key="clear_btn", on_click=_clear)
    with c4:
        width_pct = st.slider("Canvas column width (%)", 40, 100, 100, 5, key="proto_width")

    layout = _layout(ss)
    base = imaging.render_base(test_image(), layout)
    markers = []
    for x, y in ss.proto_points:
        bx, by = canvas.original_to_backdrop(layout, x, y)
        markers.append(imaging.MarkerSpec(bx, by, "circle", "#C0392B"))
    bitmap = imaging.draw_overlay(base, markers, [])

    cols = st.columns([width_pct, max(1, 100 - width_pct)]) if width_pct < 100 else [st.container()]
    with cols[0]:
        value = streamlit_image_coordinates(
            bitmap, key=KEY, width="stretch", cursor="crosshair",
            click_and_drag=(ss.get("proto_tool") == "pan"), on_click=_on_canvas,
            png_compression_level=3,
        )

    if ss.get("proto_mode") == "naive" and value and "x" in value:
        # Deliberately wrong: every rerun re-reads the same component value.
        click = canvas.parse_click(value, layout, last_ts=None)
        if click and click.inside:
            ss.proto_points.append([click.x, click.y])

    v = layout.view
    debug = {
        "streamlit": st.__version__,
        "runs": ss.proto_runs,
        "zoom": ss.proto_zoom,
        "layout": {"bw": layout.bw, "bh": layout.bh, "ox": layout.ox, "oy": layout.oy,
                   "rw": layout.rw, "rh": layout.rh, "x0": v.x0, "y0": v.y0, "cw": v.cw, "ch": v.ch},
        "targets": TARGETS,
        "last_payload": ss.proto_last_payload,
        "points": ss.proto_points,
    }
    st.code(json.dumps(debug), language="json")


if __name__ == "__main__":
    st.set_page_config(page_title="PlotPoint M1 prototype", layout="wide")
    run()
