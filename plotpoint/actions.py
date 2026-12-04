"""Widget callbacks: every user event that changes state goes through here.

Each function is passed as ``on_click``/``on_change`` to a widget, so it runs
exactly once per event, before the script body renders the new state.
The same function is used by a toolbar button and its menu twin, so both
always behave identically.
"""

from __future__ import annotations

import streamlit as st

from . import calibration as cal
from . import canvas, export, model, state
from .state import TOOL_CALIBRATE, TOOL_DIGITIZE, TOOL_PAN, TOOL_SELECT

CANVAS_KEY = "canvas"


# --------------------------------------------------------------------------- menus
MENU_KEYS = ("menu_file", "menu_edit", "menu_view", "menu_tools", "menu_help")


def close_menus() -> None:
    for key in MENU_KEYS:
        if key in st.session_state:
            st.session_state[key] = False


def run_menu(action, *args) -> None:
    """Menu item callback: close the drop-down menu, then run the same action as the toolbar twin."""
    close_menus()
    action(*args)


# --------------------------------------------------------------------------- tools & view
def set_tool(tool: str) -> None:
    d, u = state.doc(), state.ui()
    if state.image() is None:
        state.notify("Open an image first.", "warning")
        return
    if tool == TOOL_DIGITIZE and not model.calibration(d).valid:
        state.notify("Finish the calibration first: place P1, P2 and P3 and enter their values.", "warning")
        return
    u.tool = tool
    if tool != TOOL_SELECT:
        u.selected_point = None


def zoom(direction: int) -> None:
    u = state.ui()
    layout = state.current_layout()
    if layout is None:
        return
    centre = layout.view.centre
    u.zoom = canvas.zoom_step(u.zoom, direction)
    u.centre = None if u.zoom == 1.0 else centre


def zoom_fit() -> None:
    u = state.ui()
    u.zoom, u.centre = 1.0, None


def toggle_refs() -> None:
    state.ui().show_refs = not state.ui().show_refs


def set_display_precision() -> None:
    state.ui().display_sig = int(st.session_state["view_display_sig"])
    state.ui().editor_version += 1


def undo() -> None:
    if not state.history().can_undo:
        state.notify("Nothing to undo.", "info")
        return
    state.undo()


def redo() -> None:
    if not state.history().can_redo:
        state.notify("Nothing to redo.", "info")
        return
    state.redo()


def show_help(topic: str) -> None:
    state.ui().show_help = topic


def close_help() -> None:
    state.ui().show_help = None


# --------------------------------------------------------------------------- canvas events
def on_canvas() -> None:
    """Callback of the canvas component: runs once per new click/drag payload."""
    handle_canvas(st.session_state.get(CANVAS_KEY))


def handle_canvas(payload) -> None:
    """Apply one canvas payload ({x, y, width, height, unix_time} or a drag) for the active tool."""
    layout = state.current_layout()
    u = state.ui()
    if layout is None or not payload:
        return

    if u.tool == TOOL_PAN:
        delta = canvas.parse_drag(payload, layout, u.last_event_ts)
        if delta is None:
            return
        u.last_event_ts = payload.get("unix_time")
        if u.zoom == 1.0:
            state.notify("Zoom in first; the whole image is already visible.", "info")
            return
        cx, cy = layout.view.centre
        u.centre = (cx + delta[0], cy + delta[1])
        return

    click = canvas.parse_click(payload, layout, u.last_event_ts)
    if click is None:
        return
    u.last_event_ts = payload.get("unix_time")
    if not click.inside:
        state.notify("Click inside the image.", "warning")
        return
    u.last_click = (click.x, click.y)
    d = state.doc()

    if u.tool == TOOL_CALIBRATE:
        index = model.next_reference_index(d)
        if index is None:
            state.notify("All three references are placed. Use Re-place next to a reference to move it, "
                         "or Recalibrate to start again.", "info")
            return
        state.commit(model.place_reference, index, click.x, click.y)

    elif u.tool == TOOL_DIGITIZE:
        _add_point(click.x, click.y)

    elif u.tool == TOOL_SELECT:
        hit = model.nearest_point(d, click.x, click.y, canvas.SELECT_TOLERANCE_PX / layout.sx)
        if hit is None:
            u.selected_point = None
        else:
            ds, pt = hit
            u.selected_point, u.active_dataset = pt.id, ds.id


def _add_point(px: float, py: float) -> None:
    u = state.ui()

    def change(work: model.Document) -> None:
        if not work.datasets:
            ds = model.add_dataset(work)
        else:
            ds = model.get_dataset(work, u.active_dataset)
        ds.visible = True
        model.add_point(work, ds.id, px, py)

    new_doc = state.commit(change)
    if new_doc is not None and u.active_dataset is None:
        u.active_dataset = new_doc.datasets[0].id


# --------------------------------------------------------------------------- image upload
def uploader_key(place: str) -> str:
    return f"upload_{place}_{state.ui().uploader_version}"


def on_upload(key: str) -> None:
    uploaded = st.session_state.get(key)
    if uploaded is None:
        return
    data = uploaded.getvalue()
    asset = state.image()
    u = state.ui()
    if asset is not None and asset.sha == state.sha_of(data):
        state.notify("That image is already open.", "info")
        u.show_open_dialog = False
        u.uploader_version += 1
        return
    if asset is not None and (model.total_points(state.doc()) > 0 or any(r.placed for r in state.doc().refs)):
        u.pending_upload = {"data": data, "name": uploaded.name, "frame": 0}
        u.show_open_dialog = False
        return
    if state.start_project(data, uploaded.name):
        state.ui().show_open_dialog = False
    else:
        state.ui().uploader_version += 1  # clear the rejected file from the uploader


def confirm_replace() -> None:
    pending = state.ui().pending_upload
    if pending:
        state.ui().pending_upload = None
        state.start_project(pending["data"], pending["name"], pending["frame"])


def cancel_replace() -> None:
    state.ui().pending_upload = None
    state.ui().uploader_version += 1


def open_dialog() -> None:
    state.ui().show_open_dialog = True


def close_open_dialog() -> None:
    state.ui().show_open_dialog = False


def on_frame_change() -> None:
    asset = state.image()
    frame = int(st.session_state["frame_select"]) - 1
    if asset is None or frame == asset.frame:
        return
    try:
        _, info = state.get_frame(asset.sha, frame, asset.data)
    except Exception as exc:  # ImageLoadError and decoder errors
        state.notify(str(exc), "error")
        return
    if (info.width, info.height) == (asset.info.width, asset.info.height):
        asset.frame, asset.info = frame, info  # same geometry: calibration and points stay valid
        state.notify(f"Showing frame {frame + 1} of {info.n_frames}.", "info")
    elif model.total_points(state.doc()) > 0 or any(r.placed for r in state.doc().refs):
        state.ui().pending_upload = {"data": asset.data, "name": asset.name, "frame": frame}
    else:
        state.start_project(asset.data, asset.name, frame)


def request_new_project() -> None:
    if state.image() is None:
        return
    state.ui().confirm_new = True


def confirm_new_project() -> None:
    state.close_project()
    state.notify("Project closed. Open an image to start again.", "info")


def cancel_new_project() -> None:
    state.ui().confirm_new = False


def on_export() -> None:
    d = state.doc()
    kept = len(export.exportable_datasets(d))
    skipped = export.excluded_datasets(d)
    text = f"Exported {kept} dataset{'s' if kept != 1 else ''} to CSV."
    if skipped:
        names = ", ".join(f"'{n}'" for n in skipped)
        text += f" Left out (no points): {names}."
    state.notify(text, "success")


# --------------------------------------------------------------------------- axes & calibration
def set_label(axis: str) -> None:
    text = " ".join(st.session_state[f"axis_{axis}_label"].split())

    def change(work: model.Document) -> None:
        if not text:
            raise model.ModelError(f"The {axis.upper()} axis label cannot be empty.")
        if axis == "x":
            work.x_label = text
        else:
            work.y_label = text

    current = state.doc().x_label if axis == "x" else state.doc().y_label
    if text != current:
        state.commit(change)


def set_scale(axis: str) -> None:
    scale = st.session_state[f"axis_{axis}_scale"]
    if scale != (state.doc().x_scale if axis == "x" else state.doc().y_scale):
        state.commit(model.set_scale, axis, scale)


def set_reference_text(index: int, axis: str) -> None:
    text = st.session_state[f"ref_{index}_{axis}"]
    ref = state.doc().refs[index]
    if text.strip() != (ref.x_text if axis == "x" else ref.y_text):
        state.commit(model.set_reference_text, index, axis, text)


def replace_reference(index: int) -> None:
    state.commit(model.clear_reference, index)
    state.ui().tool = TOOL_CALIBRATE
    state.ui().selected_point = None


def recalibrate() -> None:
    """Remove all three reference positions (typed values are kept) and return to the Calibrate tool."""
    def change(work: model.Document) -> None:
        for i in range(3):
            work.refs[i].px = work.refs[i].py = None
        model.refresh_data(work)

    if any(r.placed for r in state.doc().refs):
        state.commit(change, success="Calibration cleared. Click P1, P2 and P3 again; Undo restores it.")
    state.ui().tool = TOOL_CALIBRATE
    state.ui().selected_point = None


# --------------------------------------------------------------------------- datasets
def select_dataset(dataset_id: int) -> None:
    u = state.ui()
    u.active_dataset = dataset_id
    if u.selected_point is not None:
        found = model.find_point(state.doc(), u.selected_point)
        if found is None or found[0].id != dataset_id:
            u.selected_point = None


def on_table_tab() -> None:
    choice = st.session_state.get("table_tabs")
    if choice is not None:
        select_dataset(choice)


def toggle_visible(dataset_id: int) -> None:
    visible = bool(st.session_state[f"dsvis_{dataset_id}"])
    state.commit(model.set_dataset_visible, dataset_id, visible)


def add_dataset() -> None:
    new_doc = state.commit(model.add_dataset)
    if new_doc is not None:
        state.ui().active_dataset = new_doc.datasets[-1].id
        state.ui().selected_point = None
        if state.ui().tool == TOOL_SELECT and model.calibration(new_doc).valid:
            state.ui().tool = TOOL_DIGITIZE


def rename_active() -> None:
    u = state.ui()
    if u.active_dataset is None:
        return
    name = st.session_state.get("ds_name", "")
    current = model.get_dataset(state.doc(), u.active_dataset).name
    if " ".join(name.split()) != current:
        state.commit(model.rename_dataset, u.active_dataset, name, success="Dataset renamed.")


def recolour_active() -> None:
    u = state.ui()
    if u.active_dataset is not None:
        colour = st.session_state["ds_color"]
        if colour.upper() != model.get_dataset(state.doc(), u.active_dataset).color.upper():
            state.commit(model.set_dataset_color, u.active_dataset, colour)


def request_delete_active() -> None:
    u = state.ui()
    if u.active_dataset is None:
        return
    ds = model.get_dataset(state.doc(), u.active_dataset)
    if ds.points:
        u.pending_delete = ds.id
    else:
        _delete_dataset(ds.id)


def confirm_delete() -> None:
    u = state.ui()
    if u.pending_delete is not None:
        _delete_dataset(u.pending_delete)
    u.pending_delete = None


def cancel_delete() -> None:
    state.ui().pending_delete = None


def _delete_dataset(dataset_id: int) -> None:
    name = model.get_dataset(state.doc(), dataset_id).name
    state.commit(model.delete_dataset, dataset_id, success=f"Deleted '{name}'. Undo restores it.")


def clear_active() -> None:
    u = state.ui()
    if u.active_dataset is None:
        return
    ds = model.get_dataset(state.doc(), u.active_dataset)
    if not ds.points:
        state.notify(f"'{ds.name}' has no points.", "info")
        return
    state.commit(model.clear_dataset, u.active_dataset, success=f"Cleared '{ds.name}'. Undo restores it.")


def delete_selected_point() -> None:
    u = state.ui()
    found = model.find_point(state.doc(), u.selected_point) if u.selected_point else None
    if found is None:
        state.notify("Select a point first: choose the Select tool, then click a marker.", "info")
        return
    ds, pt = found
    state.commit(model.delete_points, ds.id, [pt.id])
    u.selected_point = None


def delete_last_point() -> None:
    """Remove the most recent point of the active dataset (one undoable step)."""
    u = state.ui()
    if u.active_dataset is None:
        return
    ds = model.get_dataset(state.doc(), u.active_dataset)
    if not ds.points:
        state.notify(f"'{ds.name}' has no points.", "info")
        return
    state.commit(model.delete_points, ds.id, [ds.points[-1].id])


# --------------------------------------------------------------------------- editable table
def on_table_commit(key: str, dataset_id: int, row_ids: list[int]) -> None:
    """Apply all edits/deletions of one data_editor interaction as ONE undoable step."""
    delta = st.session_state.get(key) or {}
    edited = delta.get("edited_rows", {}) or {}
    deleted = delta.get("deleted_rows", []) or []
    asset = state.image()
    size = (asset.info.width, asset.info.height) if asset else (0, 0)

    def change(work: model.Document) -> None:
        ds = model.get_dataset(work, dataset_id)
        by_id = {p.id: p for p in ds.points}
        for pos, cols in edited.items():
            pos = int(pos)
            pid = row_ids[pos]
            pt = by_id[pid]
            x = cols.get("x", pt.x)
            y = cols.get("y", pt.y)
            if x is None or y is None:
                raise model.ModelError(f"Row {pos + 1}: a coordinate cannot be empty.")
            try:
                model.set_point_data(work, dataset_id, pid, float(x), float(y), size)
            except model.ModelError as exc:
                raise model.ModelError(f"Row {pos + 1}: {exc}") from None
        if deleted:
            model.delete_points(work, dataset_id, [row_ids[int(pos)] for pos in deleted])

    if edited or deleted:
        state.commit(change)
    state.ui().editor_version += 1  # fresh editor: no stale delta can ever be re-applied


def scale_label(scale: str) -> str:
    return "Log₁₀" if scale == cal.LOG else "Linear"
