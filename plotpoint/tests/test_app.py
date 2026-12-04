"""Integration tests of the complete Streamlit page (streamlit.testing.v1.AppTest).

The real ``app.py`` is run in Streamlit's test runtime, so every panel is rendered
and every widget callback runs exactly as in the browser. The only thing AppTest
cannot do is click the image component, so canvas clicks are sent as the exact
payload the component produces ({x, y, width, height, unix_time} in display pixels)
through ``actions.handle_canvas``, the function the component's callback calls.

Browser-level behaviour (real mouse clicks, keyboard shortcuts, downloads, layout)
is covered by tests/e2e/app_e2e.js.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402

from plotpoint import canvas, export, model  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))
import make_demo_graph as demo  # noqa: E402

os.environ["PLOTPOINT_APP"] = str(ROOT / "app.py")


def _driver():
    """Test script: apply queued commands (like widget callbacks), then run app.py unchanged."""
    import os
    import runpy

    import streamlit as st

    from plotpoint import actions, state

    state.init()
    for name, args in st.session_state.pop("_cmds", []):
        if name == "upload":
            state.start_project(*args)
        else:
            getattr(actions, name)(*args)
    runpy.run_path(os.environ["PLOTPOINT_APP"], run_name="__main__")


@pytest.fixture(scope="module")
def demo_png() -> bytes:
    buffer = io.BytesIO()
    demo.make().save(buffer, "PNG")
    return buffer.getvalue()


def new_app() -> AppTest:
    at = AppTest.from_function(_driver, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def send(at: AppTest, *commands) -> AppTest:
    at.session_state["_cmds"] = list(commands)
    at.run()
    assert not at.exception, at.exception
    return at


_clock = [1000.0]


def click(at: AppTest, x: float, y: float):
    """The payload the image component sends for a click on original pixel (x, y)."""
    u, asset = at.session_state["pp_ui"], at.session_state["pp_image"]
    layout = canvas.make_layout(canvas.make_view(asset.info.width, asset.info.height, u.zoom, u.centre))
    bx, by = canvas.original_to_backdrop(layout, x, y)
    _clock[0] += 1.0
    return ("handle_canvas", ({"x": bx, "y": by, "width": layout.bw, "height": layout.bh, "unix_time": _clock[0]},))


def doc(at) -> model.Document:
    return at.session_state["pp_doc"]


def ui(at):
    return at.session_state["pp_ui"]


def toasts(at) -> list[str]:
    return [t.value for t in at.toast]


def calibrate(at: AppTest) -> AppTest:
    g = demo.geometry()
    send(at, click(at, *g["p1"]["px"]))
    at.text_input(key="ref_0_x").input("300").run()
    at.text_input(key="ref_0_y").input("0").run()
    send(at, click(at, *g["p2"]["px"]))
    at.text_input(key="ref_1_x").input("650").run()
    send(at, click(at, *g["p3"]["px"]))
    at.text_input(key="ref_2_y").input("2.0").run()
    assert not at.exception, at.exception
    return at


@pytest.fixture()
def loaded(demo_png) -> AppTest:
    at = new_app()
    return send(at, ("upload", (demo_png, "demo_spectrum.png")))


@pytest.fixture()
def calibrated(loaded) -> AppTest:
    return calibrate(loaded)


# --------------------------------------------------------------------------- upload state
def test_empty_state_renders_upload_screen():
    at = new_app()
    assert at.session_state["pp_image"] is None
    assert at.button(key="tool_digitize").disabled
    assert at.get("download_button")[0].proto.disabled  # File menu + toolbar export both disabled
    assert all(b.proto.disabled for b in at.get("download_button"))


def test_upload_starts_project_in_calibrate_mode(loaded):
    asset = loaded.session_state["pp_image"]
    assert (asset.info.width, asset.info.height, asset.info.format) == (1200, 800, "PNG")
    assert ui(loaded).tool == "calibrate"
    assert [d.name for d in doc(loaded).datasets] == ["Dataset 1"]
    assert any("Loaded demo_spectrum.png" in t for t in toasts(loaded))


def test_unreadable_upload_is_rejected_with_message():
    at = new_app()
    send(at, ("upload", (b"this is not an image", "notes.png")))
    assert at.session_state["pp_image"] is None
    assert toasts(at), "the user must be told why"


# --------------------------------------------------------------------------- calibration
def test_calibration_workflow_switches_to_digitize(calibrated):
    result = model.calibration(doc(calibrated))
    assert result.valid
    assert ui(calibrated).tool == "digitize"
    x, y = result.transform.pixel_to_data(*demo.to_px(450, 1.2))
    assert x == pytest.approx(450, abs=1e-9) and y == pytest.approx(1.2, abs=1e-9)


def test_blank_inherited_values_shown_as_placeholders(calibrated):
    assert at_placeholder(calibrated, "ref_1_y") == "= P1 Y"
    assert at_placeholder(calibrated, "ref_2_x") == "= P1 X"


def at_placeholder(at, key):
    return at.text_input(key=key).proto.placeholder


def test_reference_inputs_disabled_until_placed(loaded):
    assert loaded.text_input(key="ref_0_x").disabled
    send(loaded, click(loaded, 200, 600))
    assert not loaded.text_input(key="ref_0_x").disabled
    assert loaded.text_input(key="ref_1_x").disabled


def test_invalid_reference_value_blocks_digitizing(calibrated):
    calibrated.text_input(key="ref_1_x").input("abc").run()
    assert not model.calibration(doc(calibrated)).valid
    assert ui(calibrated).tool == "calibrate"
    assert calibrated.button(key="tool_digitize").disabled
    calibrated.text_input(key="ref_1_x").input("650").run()
    assert ui(calibrated).tool == "digitize"


def test_log_scale_with_zero_reference_is_rejected(calibrated):
    calibrated.selectbox(key="axis_y_scale").select("log10").run()
    result = model.calibration(doc(calibrated))
    assert not result.valid and any("greater than 0" in e for e in result.errors)


def test_recalibrate_clears_positions_keeps_values_and_is_undoable(calibrated):
    calibrated.button(key="recalibrate").click().run()
    d = doc(calibrated)
    assert not any(r.placed for r in d.refs)
    assert d.refs[0].x_text == "300"
    assert ui(calibrated).tool == "calibrate"
    calibrated.button(key="tb_undo").click().run()
    assert model.calibration(doc(calibrated)).valid
    assert ui(calibrated).tool == "digitize"


def test_replace_single_reference(calibrated):
    calibrated.button(key="ref_replace_1").click().run()
    assert not doc(calibrated).refs[1].placed
    send(calibrated, click(calibrated, *demo.to_px(650, 0)))
    assert model.calibration(doc(calibrated)).valid


def test_fourth_calibration_click_adds_nothing(calibrated):
    calibrated.button(key="tool_calibrate").click().run()
    before = [(r.px, r.py) for r in doc(calibrated).refs]
    send(calibrated, click(calibrated, 500, 500))
    assert [(r.px, r.py) for r in doc(calibrated).refs] == before


# --------------------------------------------------------------------------- digitizing
def test_digitize_points_exact_and_in_click_order(calibrated):
    pts = [(400, 1.0), (325, 0.233), (600, 0.16)]
    for x, y in pts:
        send(calibrated, click(calibrated, *demo.to_px(x, y)))
    got = [(p.x, p.y) for p in doc(calibrated).datasets[0].points]
    for (x, y), (gx, gy) in zip(pts, got):
        assert gx == pytest.approx(x, abs=1e-9) and gy == pytest.approx(y, abs=1e-9)
    assert len(got) == 3


def test_repeated_payload_is_not_added_twice(calibrated):
    cmd = click(calibrated, *demo.to_px(400, 1.0))
    send(calibrated, cmd)
    send(calibrated, cmd)  # same unix_time: a rerun, not a new click
    calibrated.run()
    assert len(doc(calibrated).datasets[0].points) == 1


def test_click_outside_image_is_ignored(calibrated):
    u, asset = ui(calibrated), calibrated.session_state["pp_image"]
    send(calibrated, ("handle_canvas", ({"x": 2, "y": 2, "width": 1120, "height": 700, "unix_time": 1.5},)))
    assert len(doc(calibrated).datasets[0].points) == 0
    assert any("inside the image" in t for t in toasts(calibrated))
    assert u is ui(calibrated) and asset is calibrated.session_state["pp_image"]


def test_points_go_to_active_dataset_with_its_own_style(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    calibrated.button(key="add_dataset").click().run()
    send(calibrated, click(calibrated, *demo.to_px(450, 0.9)))
    a, b = doc(calibrated).datasets
    assert len(a.points) == 1 and len(b.points) == 1
    assert (a.color, a.marker) != (b.color, b.marker)
    assert ui(calibrated).active_dataset == b.id


def test_undo_redo_buttons(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    send(calibrated, click(calibrated, *demo.to_px(450, 1.7)))
    calibrated.button(key="tb_undo").click().run()
    assert len(doc(calibrated).datasets[0].points) == 1
    calibrated.button(key="tb_redo").click().run()
    assert len(doc(calibrated).datasets[0].points) == 2
    assert calibrated.button(key="tb_redo").disabled


# --------------------------------------------------------------------------- datasets
def test_rename_and_duplicate_name_rejected(calibrated):
    calibrated.text_input(key="ds_name").input("Sample A").run()
    calibrated.button(key="add_dataset").click().run()
    calibrated.text_input(key="ds_name").input("sample a").run()
    names = [d.name for d in doc(calibrated).datasets]
    assert names == ["Sample A", "Dataset 1"]  # new datasets take the first free "Dataset n" name
    assert any("already exists" in t for t in toasts(calibrated))
    assert calibrated.text_input(key="ds_name").value == "Dataset 1"  # the box reverts to the model


def test_visibility_hides_markers_but_still_exports(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    calibrated.checkbox(key="dsvis_1").uncheck().run()
    d = doc(calibrated)
    assert d.datasets[0].visible is False
    assert export.build_csv(d).startswith("Dataset 1,")


def test_select_and_delete_point(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    calibrated.button(key="tool_select").click().run()
    x, y = demo.to_px(400, 1.0)
    send(calibrated, click(calibrated, x + 3, y - 2))  # within the selection tolerance
    pid = doc(calibrated).datasets[0].points[0].id
    assert ui(calibrated).selected_point == pid
    calibrated.button(key="pt_delete").click().run()
    assert doc(calibrated).datasets[0].points == []


def test_delete_dataset_needs_confirmation_and_is_undoable(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    calibrated.button(key="ds_delete").click().run()
    assert ui(calibrated).pending_delete == 1 and len(doc(calibrated).datasets) == 1
    send(calibrated, ("confirm_delete", ()))
    assert doc(calibrated).datasets == []
    calibrated.button(key="tb_undo").click().run()
    assert len(doc(calibrated).datasets) == 1


def test_recolour_dataset(calibrated):
    calibrated.color_picker(key="ds_color").pick("#112233").run()
    assert doc(calibrated).datasets[0].color == "#112233"


# --------------------------------------------------------------------------- table, export, view
def test_table_commit_moves_marker_with_inverse_transform(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    send(calibrated, click(calibrated, *demo.to_px(450, 1.7)))
    d = doc(calibrated)
    ds = d.datasets[0]
    key = "test_table_delta"
    calibrated.session_state[key] = {"edited_rows": {0: {"x": 500.0}}, "deleted_rows": [1], "added_rows": []}
    send(calibrated, ("on_table_commit", (key, ds.id, [p.id for p in ds.points])))
    ds = doc(calibrated).datasets[0]
    assert len(ds.points) == 1
    assert ds.points[0].x == 500.0
    assert ds.points[0].px == pytest.approx(demo.to_px(500, 1.0)[0], abs=1e-6)
    calibrated.button(key="tb_undo").click().run()  # one commit = one undo step
    assert len(doc(calibrated).datasets[0].points) == 2


def test_table_commit_rejects_whole_edit_if_any_value_invalid(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    ds = doc(calibrated).datasets[0]
    key = "test_table_delta"
    calibrated.session_state[key] = {"edited_rows": {0: {"x": 1e9}}, "deleted_rows": [], "added_rows": []}
    send(calibrated, ("on_table_commit", (key, ds.id, [p.id for p in ds.points])))
    assert doc(calibrated).datasets[0].points[0].x == pytest.approx(400, abs=1e-9)
    assert any("far outside the image" in t for t in toasts(calibrated))


def test_export_matches_assignment_format_and_reports_excluded(calibrated):
    calibrated.text_input(key="axis_x_label").input("Wavelength (nm)").run()
    calibrated.text_input(key="axis_y_label").input("Absorbance (AU)").run()
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    calibrated.button(key="add_dataset").click().run()
    exports = calibrated.get("download_button")
    assert not any(b.proto.disabled for b in exports)
    text = export.build_csv(doc(calibrated))
    # Header rows exact; values to 1e-12 (the affine solve leaves ~1e-16 float rounding, written at full precision).
    lines = text.split("\r\n")
    assert lines[:2] == ["Dataset 1,", "Wavelength (nm),Absorbance (AU)"] and lines[3:] == [""]
    x, y = map(float, lines[2].split(","))
    assert x == pytest.approx(400, abs=1e-12) and y == pytest.approx(1.0, abs=1e-12)
    send(calibrated, ("on_export", ()))
    assert any("Left out (no points): 'Dataset 2'" in t for t in toasts(calibrated))  # first is still 'Dataset 1'


def test_empty_axis_label_rejected(calibrated):
    calibrated.text_input(key="axis_x_label").input("   ").run()
    assert doc(calibrated).x_label == "X"
    assert any("cannot be empty" in t for t in toasts(calibrated))


def test_zoom_limits_and_fit(loaded):
    for _ in range(10):
        if not loaded.button(key="tb_zoom_in").disabled:
            loaded.button(key="tb_zoom_in").click().run()
    assert ui(loaded).zoom == canvas.ZOOM_LEVELS[-1]
    assert loaded.button(key="tb_zoom_in").disabled
    loaded.button(key="tb_fit").click().run()
    assert ui(loaded).zoom == 1.0 and ui(loaded).centre is None


def test_menu_item_closes_menu_and_runs_action(loaded):
    loaded.session_state["menu_view"] = True
    loaded.button(key="m_zin").click().run()
    assert ui(loaded).zoom == 1.5
    assert loaded.session_state["menu_view"] is False


# --------------------------------------------------------------------------- project lifecycle
class FakeUpload:
    """What st.file_uploader stores in session state: an object with .name and .getvalue()."""

    def __init__(self, data: bytes, name: str):
        self.data, self.name = data, name

    def getvalue(self) -> bytes:
        return self.data


def test_new_upload_with_work_asks_before_replacing(calibrated):
    send(calibrated, click(calibrated, *demo.to_px(400, 1.0)))
    other = io.BytesIO()
    Image.new("L", (640, 480), 255).save(other, "GIF")
    calibrated.session_state["fake_upload"] = FakeUpload(other.getvalue(), "blank.gif")
    send(calibrated, ("on_upload", ("fake_upload",)))
    assert calibrated.session_state["pp_image"].name == "demo_spectrum.png"  # nothing replaced yet
    assert ui(calibrated).pending_upload["name"] == "blank.gif"
    send(calibrated, ("confirm_replace", ()))
    asset = calibrated.session_state["pp_image"]
    assert asset.name == "blank.gif" and asset.info.grayscale
    assert model.total_points(doc(calibrated)) == 0 and not calibrated.session_state["pp_history"].can_undo


def test_same_image_again_is_not_reloaded(loaded, demo_png):
    loaded.session_state["fake_upload"] = FakeUpload(demo_png, "copy.png")
    send(loaded, ("on_upload", ("fake_upload",)))
    assert loaded.session_state["pp_image"].name == "demo_spectrum.png"
    assert any("already open" in t for t in toasts(loaded))


def test_new_project_returns_to_upload_screen(calibrated):
    send(calibrated, ("request_new_project", ()))
    assert ui(calibrated).confirm_new
    send(calibrated, ("confirm_new_project", ()))
    assert calibrated.session_state["pp_image"] is None


def test_multi_frame_gif_frame_selector():
    frames = [Image.new("RGB", (300, 200), c) for c in ("white", "black")]
    buffer = io.BytesIO()
    frames[0].save(buffer, "GIF", save_all=True, append_images=frames[1:])
    at = new_app()
    send(at, ("upload", (buffer.getvalue(), "two.gif")))
    assert at.selectbox(key="frame_select").options == ["1", "2"]
    at.selectbox(key="frame_select").select(2).run()
    assert at.session_state["pp_image"].frame == 1


def test_help_dialog_topics_render(loaded):
    for topic in ("start", "calibration", "shortcuts", "about"):
        send(loaded, ("show_help", (topic,)))
        assert any(topic_word in " ".join(m.value for m in loaded.markdown) for topic_word in
                   ("Getting started", "Calibration guide", "Keyboard shortcuts", "About PlotPoint"))
        send(loaded, ("close_help", ()))
