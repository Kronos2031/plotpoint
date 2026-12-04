"""M5 QA scenarios run through the complete app (AppTest), complementing tests/test_app.py.

* all four axis-scale combinations on a rotated graph, end to end through the inspector widgets;
* every upload format and colour mode, EXIF orientation, multi-page TIFF, and every rejection path;
* dataset identity, colour and isolation under rename / delete / undo;
* multi-cell table edits and marker synchronisation;
* tool and dataset switching never losing or duplicating points.

Numerical tolerance: pixel -> data -> pixel round trips must agree within 1e-6 px, and
digitized values within 1e-9 relative, because these clicks are sent as exact payloads.
"""

from __future__ import annotations

import io
import math

import pytest
from PIL import Image

from conftest import SyntheticGraph
from plotpoint import calibration as cal
from plotpoint import export, imaging, model
from test_app import FakeUpload, click, doc, new_app, send, toasts, ui


def blank_png(size=(1200, 800)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, "PNG")
    return buffer.getvalue()


def calibrate_through_inspector(at, g: SyntheticGraph):
    """Set the scales, click the three references and type their values, as a user would."""
    at.selectbox(key="axis_x_scale").select(g.x_scale).run()
    at.selectbox(key="axis_y_scale").select(g.y_scale).run()
    (x0, y0), (x1, _), (_, y1) = g.references()
    send(at, click(at, *g.to_pixel(x0, y0)))
    at.text_input(key="ref_0_x").input(repr(x0)).run()
    at.text_input(key="ref_0_y").input(repr(y0)).run()
    send(at, click(at, *g.to_pixel(x1, y0)))
    at.text_input(key="ref_1_x").input(repr(x1)).run()
    send(at, click(at, *g.to_pixel(x0, y1)))
    at.text_input(key="ref_2_y").input(repr(y1)).run()
    assert not at.exception, at.exception


CONFIGS = [
    (cal.LINEAR, cal.LINEAR, (0.0, 10.0), (0.0, 50.0)),
    (cal.LINEAR, cal.LOG, (0.0, 10.0), (1.0, 1000.0)),
    (cal.LOG, cal.LINEAR, (10.0, 1e4), (-5.0, 5.0)),
    (cal.LOG, cal.LOG, (1e-3, 1e2), (1e-6, 1.0)),
]


@pytest.mark.parametrize("angle", [0.0, 6.0, -9.0])
@pytest.mark.parametrize("xs, ys, xr, yr", CONFIGS, ids=["lin-lin", "lin-log", "log-lin", "log-log"])
def test_four_axis_combinations_on_rotated_graph_through_app(xs, ys, xr, yr, angle):
    g = SyntheticGraph(xs, ys, angle_deg=angle, x_range=xr, y_range=yr)
    at = new_app()
    send(at, ("upload", (blank_png(), "graph.png")))
    calibrate_through_inspector(at, g)
    result = model.calibration(doc(at))
    assert result.valid, result.errors
    assert ui(at).tool == "digitize"

    def mid(lo, hi, scale, f):
        return cal.from_linear(cal.to_linear(lo, scale) + f * (cal.to_linear(hi, scale) - cal.to_linear(lo, scale)), scale)

    truth = [(mid(*xr, xs, f), mid(*yr, ys, h)) for f, h in ((0.2, 0.7), (0.5, 0.5), (0.85, 0.1))]
    for x, y in truth:
        send(at, click(at, *g.to_pixel(x, y)))
    pts = doc(at).datasets[0].points
    assert len(pts) == 3
    for (x, y), p in zip(truth, pts):
        assert p.x == pytest.approx(x, rel=1e-9, abs=1e-12)
        assert p.y == pytest.approx(y, rel=1e-9, abs=1e-12)
        bx, by = result.transform.data_to_pixel(p.x, p.y)  # inverse transform
        assert math.hypot(bx - p.px, by - p.py) < 1e-6


def test_degenerate_calibration_rejected_with_message():
    at = new_app()
    send(at, ("upload", (blank_png(), "graph.png")))
    for px in ((100, 700), (600, 700), (1100, 700)):  # three collinear clicks
        send(at, click(at, *px))
    at.text_input(key="ref_0_x").input("0").run()
    at.text_input(key="ref_0_y").input("0").run()
    at.text_input(key="ref_1_x").input("5").run()
    at.text_input(key="ref_2_y").input("5").run()
    result = model.calibration(doc(at))
    assert not result.valid and any("straight line" in e for e in result.errors)
    assert at.button(key="tool_digitize").disabled


def test_negative_log_value_rejected_with_message():
    at = new_app()
    g = SyntheticGraph(cal.LINEAR, cal.LOG, x_range=(0.0, 10.0), y_range=(1.0, 100.0))
    send(at, ("upload", (blank_png(), "graph.png")))
    calibrate_through_inspector(at, g)
    at.text_input(key="ref_2_y").input("-100").run()
    result = model.calibration(doc(at))
    assert not result.valid and any("greater than 0" in e for e in result.errors)


# --------------------------------------------------------------------------- uploads
def encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, fmt, **kw)
    return buffer.getvalue()


COLOUR = Image.new("RGB", (320, 200), (30, 90, 200))
GREY = Image.new("L", (320, 200), 128)


@pytest.mark.parametrize("name, data, fmt, grey", [
    ("c.png", encode(COLOUR, "PNG"), "PNG", False),
    ("g.png", encode(GREY, "PNG"), "PNG", True),
    ("c.jpg", encode(COLOUR, "JPEG", quality=95), "JPEG", False),
    ("g.jpeg", encode(GREY, "JPEG", quality=95), "JPEG", True),
    ("c.gif", encode(COLOUR.convert("P"), "GIF"), "GIF", False),
    ("g.gif", encode(GREY, "GIF"), "GIF", True),
    ("c.tif", encode(COLOUR, "TIFF"), "TIFF", False),
    ("g.tiff", encode(GREY, "TIFF", compression="tiff_lzw"), "TIFF", True),
    ("g16.png", encode(Image.new("I;16", (320, 200), 40000), "PNG"), "PNG", True),
])
def test_every_format_and_colour_mode_loads_through_app(name, data, fmt, grey):
    at = new_app()
    send(at, ("upload", (data, name)))
    asset = at.session_state["pp_image"]
    assert asset is not None, toasts(at)
    assert (asset.info.format, asset.info.width, asset.info.height, asset.info.grayscale) == (fmt, 320, 200, grey)
    assert ui(at).tool == "calibrate"


def test_exif_rotated_jpeg_uses_displayed_orientation():
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise on display
    data = encode(Image.new("RGB", (320, 200), "white"), "JPEG", exif=exif)
    at = new_app()
    send(at, ("upload", (data, "phone.jpg")))
    info = at.session_state["pp_image"].info
    assert (info.width, info.height, info.exif_rotated) == (200, 320, True)


def test_multipage_tiff_page_selector():
    pages = [Image.new("RGB", (320, 200), c) for c in ("white", "red", "blue")]
    data = encode(pages[0], "TIFF", save_all=True, append_images=pages[1:])
    at = new_app()
    send(at, ("upload", (data, "scan.tif")))
    assert at.selectbox(key="frame_select").options == ["1", "2", "3"]
    at.selectbox(key="frame_select").select(3).run()
    assert at.session_state["pp_image"].frame == 2


@pytest.mark.parametrize("name, data, message", [
    ("broken.png", encode(COLOUR, "PNG")[:200], "could not be decoded"),
    ("notes.txt", b"plain text, not an image", "not a readable image"),
    ("pic.bmp", encode(COLOUR, "BMP"), "not supported"),
    ("huge.png", encode(Image.new("1", (8000, 7000), 1), "PNG"), "too large"),
])
def test_bad_uploads_rejected_with_reason(name, data, message):
    at = new_app()
    at.session_state["fake_upload"] = FakeUpload(data, name)
    send(at, ("on_upload", ("fake_upload",)))
    assert at.session_state["pp_image"] is None
    assert any(message in t for t in toasts(at)), toasts(at)


def test_upload_limit_configured():
    text = open(imaging.__file__.replace("plotpoint/imaging.py", ".streamlit/config.toml"), encoding="utf-8").read()
    assert "maxUploadSize = 25" in text
    assert imaging.MAX_PIXELS == 50_000_000


# --------------------------------------------------------------------------- datasets
@pytest.fixture()
def lin():
    at = new_app()
    send(at, ("upload", (blank_png(), "graph.png")))
    calibrate_through_inspector(at, SyntheticGraph(x_range=(0.0, 10.0), y_range=(0.0, 10.0)))
    return at


def test_dataset_identity_colour_and_isolation(lin):
    g = SyntheticGraph()
    send(lin, click(lin, *g.to_pixel(1, 1)))
    lin.button(key="add_dataset").click().run()
    send(lin, click(lin, *g.to_pixel(2, 2)))
    send(lin, click(lin, *g.to_pixel(3, 3)))
    lin.button(key="add_dataset").click().run()
    send(lin, click(lin, *g.to_pixel(4, 4)))
    before = {d.id: (d.color, d.marker, [(p.id, p.x, p.y) for p in d.points]) for d in doc(lin).datasets}
    assert len(set(before)) == 3 and len({c for c, _, _ in before.values()}) == 3

    send(lin, ("select_dataset", (2,)))
    lin.text_input(key="ds_name").input("Run 2").run()
    after = {d.id: (d.color, d.marker, [(p.id, p.x, p.y) for p in d.points]) for d in doc(lin).datasets}
    assert after == before  # rename changes nothing but the name
    assert model.get_dataset(doc(lin), 2).name == "Run 2"

    lin.button(key="ds_delete").click().run()
    send(lin, ("confirm_delete", ()))
    remaining = {d.id: (d.color, d.marker, [(p.id, p.x, p.y) for p in d.points]) for d in doc(lin).datasets}
    assert remaining == {k: v for k, v in before.items() if k != 2}  # others untouched

    lin.button(key="add_dataset").click().run()
    new = doc(lin).datasets[-1]
    assert new.id == 4  # IDs are never reused
    assert new.name not in {d.name for d in doc(lin).datasets[:-1]}
    lin.button(key="tb_undo").click().run()
    lin.button(key="tb_undo").click().run()
    restored = {d.id: (d.color, d.marker, [(p.id, p.x, p.y) for p in d.points]) for d in doc(lin).datasets}
    assert restored == after


def test_switching_tools_and_datasets_keeps_points(lin):
    g = SyntheticGraph()
    send(lin, click(lin, *g.to_pixel(5, 5)))
    for tool in ("select", "pan", "calibrate", "digitize", "select"):
        lin.button(key=f"tool_{tool}").click().run()
    lin.button(key="add_dataset").click().run()
    send(lin, ("select_dataset", (1,)))
    lin.run()
    lin.run()
    assert model.total_points(doc(lin)) == 1


def test_points_never_duplicated_across_many_reruns(lin):
    g = SyntheticGraph()
    cmd = click(lin, *g.to_pixel(5, 5))
    send(lin, cmd)
    for _ in range(5):
        send(lin, cmd)  # the component re-sends its last value on every rerun
        lin.run()
    assert model.total_points(doc(lin)) == 1


def test_multi_cell_table_edit_is_one_step_and_moves_markers(lin):
    g = SyntheticGraph()
    for v in (1, 2, 3):
        send(lin, click(lin, *g.to_pixel(v, v)))
    lin.button(key="add_dataset").click().run()
    send(lin, click(lin, *g.to_pixel(9, 9)))
    other = [(p.px, p.py) for p in doc(lin).datasets[1].points]
    ds = doc(lin).datasets[0]
    key = "qa_delta"
    lin.session_state[key] = {"edited_rows": {0: {"x": 4.0, "y": 6.0}, 2: {"y": 0.5}}, "deleted_rows": [], "added_rows": []}
    send(lin, ("on_table_commit", (key, ds.id, [p.id for p in ds.points])))
    pts = doc(lin).datasets[0].points
    assert [(p.x, p.y) for p in pts] == [(4.0, 6.0), pytest.approx((2, 2)), (pytest.approx(3), 0.5)]
    for p, (x, y) in zip(pts, [(4, 6), (2, 2), (3, 0.5)]):
        ex, ey = g.to_pixel(x, y)
        assert math.hypot(p.px - ex, p.py - ey) < 1e-6  # marker moved exactly onto the new values
    assert [(p.px, p.py) for p in doc(lin).datasets[1].points] == other  # other dataset untouched
    lin.button(key="tb_undo").click().run()
    assert [round(p.x, 9) for p in doc(lin).datasets[0].points] == [1, 2, 3]


def test_log_axis_table_edit_rejects_non_positive(lin):
    at = new_app()
    g = SyntheticGraph(cal.LOG, cal.LOG, x_range=(1.0, 1000.0), y_range=(0.01, 10.0))
    send(at, ("upload", (blank_png(), "graph.png")))
    calibrate_through_inspector(at, g)
    send(at, click(at, *g.to_pixel(10, 1)))
    ds = doc(at).datasets[0]
    at.session_state["qa_delta"] = {"edited_rows": {0: {"x": -5.0}}, "deleted_rows": [], "added_rows": []}
    send(at, ("on_table_commit", ("qa_delta", ds.id, [p.id for p in ds.points])))
    assert doc(at).datasets[0].points[0].x == pytest.approx(10)
    assert any("Logarithmic axis" in t for t in toasts(at)), toasts(at)


def test_csv_from_app_session_matches_assignment_layout(lin):
    lin.text_input(key="axis_x_label").input("x-label").run()
    lin.text_input(key="axis_y_label").input("y-label").run()
    g = SyntheticGraph()
    data = [[(0, 2), (1, 4), (2, 6)], [(3, 1), (2, 2), (5, 2)], [(5, 2), (4, 4), (3, 1)]]
    for i, series in enumerate(data):
        if i:
            lin.button(key="add_dataset").click().run()
        for x, y in series:
            send(lin, click(lin, *g.to_pixel(x, y)))
    for i, ds in enumerate(doc(lin).datasets):  # snap tiny float noise as a user would by typing exact values
        key = f"snap_{i}"
        lin.session_state[key] = {"edited_rows": {j: {"x": float(x), "y": float(y)} for j, (x, y) in enumerate(data[i])},
                                  "deleted_rows": [], "added_rows": []}
        send(lin, ("on_table_commit", (key, ds.id, [p.id for p in ds.points])))
    expected = open(__file__.replace("test_app_qa.py", "fixtures/assignment_example.csv"), encoding="utf-8").read()
    assert export.build_csv(doc(lin)).replace("\r\n", "\n") == expected
