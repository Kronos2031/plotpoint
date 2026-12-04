"""Streamlit UI builders, one function per region of the workstation design.

Regions (Design artboards 1-3):
    menubar()     28 px menu bar: File, Edit, View, Tools, Help
    toolbar()     32 px action toolbar
    explorer()    left 200 px project / dataset explorer
    workspace()   central canvas (streamlit-image-coordinates)
    datapanel()   bottom coordinate table
    inspector()   right 232 px properties / calibration inspector
    statusbar()   22 px status bar fixed to the bottom of the window
    empty_state() the Upload artboard (no image loaded)
    dialogs()     modal dialogs (open image, confirmations, help)

These functions only READ state and create widgets. Every change happens in a
callback from ``actions`` (see the module docstring of ``state``).
"""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st
from streamlit_image_coordinates import streamlit_image_coordinates

from . import __version__, actions, canvas, export, imaging, model, state, theme
from . import calibration as cal
from .state import TOOL_CALIBRATE, TOOL_DIGITIZE, TOOL_NAMES, TOOL_PAN, TOOL_SELECT

UPLOAD_TYPES = ["png", "jpg", "jpeg", "gif", "tif", "tiff"]
REF_SHORT = ("P1", "P2", "P3")
REF_HINTS = (
    "Click the axis origin, or any point whose X and Y values you know.",
    "Click a labelled tick on the X axis.",
    "Click a labelled tick on the Y axis with a known value to complete calibration.",
)
SHORTCUTS = {
    "open": None, "select": "V", "calibrate": "K", "digitize": "D", "pan": "H",
    "undo": "Ctrl+Z", "redo": "Ctrl+Shift+Z", "zoom_in": "I", "zoom_out": "O", "fit": "F",
}


def esc(text) -> str:
    return html.escape(str(text))


def fmt(value: float | None, sig: int = 6) -> str:
    if value is None:
        return "—"
    return f"{value:.{sig}g}"


# --------------------------------------------------------------------------- derived view data
def calibration_status(doc: model.Document) -> tuple[str, str, str]:
    """(key, label, detail) for the explorer summary and the status bar."""
    result = model.calibration(doc)
    placed = result.placed
    if result.valid:
        return "ok", "Calibrated", "3 / 3 reference points set"
    if placed == 0:
        return "none", "Not started", "0 / 3 reference points set"
    if placed < 3:
        return "progress", "In progress", f"{placed} / 3 reference points set"
    return "invalid", "Needs attention", result.errors[0] if result.errors else "Check the reference values"


def _csv_payload(doc: model.Document) -> tuple[str, str | None]:
    problem = export.export_problem(doc)
    if problem:
        return "", problem
    return export.build_csv(doc), None


# --------------------------------------------------------------------------- menu bar
def menubar(has_image: bool) -> None:
    d, u, h = state.doc(), state.ui(), state.history()
    csv_text, problem = _csv_payload(d)
    asset = state.image()
    with st.container(horizontal=True, key="menubar", vertical_alignment="center", gap=None):
        st.html('<div class="pp-logo"><span class="mark">//</span></div>', width="content")
        with st.popover("File", type="tertiary", key="menu_file", on_change="rerun"):
            st.button("Open image…", key="m_open", icon=":material/folder_open:", on_click=actions.run_menu, args=(actions.open_dialog,),
                      width="stretch", type="tertiary")
            st.download_button(
                "Export CSV", data=csv_text, file_name=export.file_name(asset.name if asset else None),
                mime="text/csv", key="m_export", icon=":material/download:", disabled=problem is not None,
                help=problem, on_click=actions.run_menu, args=(actions.on_export,), width="stretch", type="tertiary")
            st.button("New project", key="m_new", icon=":material/note_add:", on_click=actions.run_menu, args=(actions.request_new_project,),
                      disabled=not has_image, width="stretch", type="tertiary")
        with st.popover("Edit", type="tertiary", key="menu_edit", on_change="rerun"):
            st.button("Undo", key="m_undo", icon=":material/undo:", on_click=actions.run_menu, args=(actions.undo,),
                      disabled=not h.can_undo, width="stretch", type="tertiary")
            st.button("Redo", key="m_redo", icon=":material/redo:", on_click=actions.run_menu, args=(actions.redo,),
                      disabled=not h.can_redo, width="stretch", type="tertiary")
            st.button("Delete selected point", key="m_delpt", icon=":material/close:",
                      on_click=actions.run_menu, args=(actions.delete_selected_point,), disabled=u.selected_point is None,
                      width="stretch", type="tertiary")
            st.button("Remove last point of active dataset", key="m_dellast", icon=":material/backspace:",
                      on_click=actions.run_menu, args=(actions.delete_last_point,), disabled=not has_image, width="stretch", type="tertiary")
            st.button("Clear active dataset", key="m_clear", icon=":material/delete_sweep:",
                      on_click=actions.run_menu, args=(actions.clear_active,), disabled=not has_image, width="stretch", type="tertiary")
        with st.popover("View", type="tertiary", key="menu_view", on_change="rerun"):
            st.button("Zoom in", key="m_zin", icon=":material/zoom_in:", on_click=actions.run_menu, args=(actions.zoom, 1),
                      disabled=not has_image or u.zoom >= canvas.ZOOM_LEVELS[-1], width="stretch", type="tertiary")
            st.button("Zoom out", key="m_zout", icon=":material/zoom_out:", on_click=actions.run_menu, args=(actions.zoom, -1),
                      disabled=not has_image or u.zoom <= 1.0, width="stretch", type="tertiary")
            st.button("Fit to window", key="m_fit", icon=":material/fit_screen:", on_click=actions.run_menu, args=(actions.zoom_fit,),
                      disabled=not has_image, width="stretch", type="tertiary")
            st.button("Hide calibration markers" if u.show_refs else "Show calibration markers",
                      key="m_refs", icon=":material/change_history:", on_click=actions.run_menu, args=(actions.toggle_refs,),
                      disabled=not has_image, width="stretch", type="tertiary")
            state.sync_widget("view_display_sig", u.display_sig)
            st.selectbox("Table precision (significant figures)", state.DISPLAY_PRECISIONS, key="view_display_sig",
                         on_change=actions.set_display_precision,
                         help="Display only. The CSV always keeps full precision.")
        with st.popover("Tools", type="tertiary", key="menu_tools", on_change="rerun"):
            calibrated = model.calibration(d).valid
            for tool, icon in ((TOOL_SELECT, "arrow_selector_tool"), (TOOL_CALIBRATE, "square_foot"),
                               (TOOL_DIGITIZE, "my_location"), (TOOL_PAN, "pan_tool")):
                mark = "  ✓" if has_image and u.tool == tool else ""
                st.button(f"{TOOL_NAMES[tool]}{mark}", key=f"m_tool_{tool}", icon=f":material/{icon}:",
                          on_click=actions.run_menu, args=(actions.set_tool, tool),
                          disabled=not has_image or (tool == TOOL_DIGITIZE and not calibrated),
                          width="stretch", type="tertiary")
            st.button("Add dataset", key="m_addds", icon=":material/add:", on_click=actions.run_menu, args=(actions.add_dataset,),
                      disabled=not has_image, width="stretch", type="tertiary")
            st.button("Recalibrate", key="m_recal", icon=":material/restart_alt:", on_click=actions.run_menu, args=(actions.recalibrate,),
                      disabled=not has_image, width="stretch", type="tertiary")
        with st.popover("Help", type="tertiary", key="menu_help", on_change="rerun"):
            for topic, label, icon in (("start", "Getting started", "school"),
                                       ("calibration", "Calibration guide", "square_foot"),
                                       ("shortcuts", "Keyboard shortcuts", "keyboard"),
                                       ("about", "About PlotPoint", "info")):
                st.button(label, key=f"m_help_{topic}", icon=f":material/{icon}:", on_click=actions.run_menu,
                          args=(actions.show_help, topic), width="stretch", type="tertiary")
        st.html(f'<div class="pp-version">PlotPoint v{esc(__version__)}</div>', width="stretch")


# --------------------------------------------------------------------------- toolbar
def _sep() -> None:
    st.html('<div class="pp-sep"></div>', width="content")


def toolbar(has_image: bool) -> None:
    d, u, h = state.doc(), state.ui(), state.history()
    calibrated = model.calibration(d).valid
    csv_text, problem = _csv_payload(d)
    asset = state.image()
    with st.container(horizontal=True, key="toolbar", vertical_alignment="center", gap=None):
        st.button("", key="tb_open", icon=":material/folder_open:", help="Open image (File → Open)",
                  on_click=actions.open_dialog, type="tertiary")
        _sep()
        for tool, icon, tip in (
            (TOOL_SELECT, "arrow_selector_tool", "Select: click a marker to select it (V)"),
            (TOOL_CALIBRATE, "square_foot", "Calibrate: place P1, P2, P3 on known axis values (K)"),
            (TOOL_DIGITIZE, "my_location", "Digitize: click data points (D)"),
            (TOOL_PAN, "pan_tool", "Pan: drag to move the zoomed view (H)"),
        ):
            active = has_image and u.tool == tool
            st.button("", key=f"tool_{tool}", icon=f":material/{icon}:", help=tip,
                      on_click=actions.set_tool, args=(tool,), type="primary" if active else "tertiary",
                      disabled=not has_image or (tool == TOOL_DIGITIZE and not calibrated),
                      shortcut=SHORTCUTS[tool])
        _sep()
        st.button("", key="tb_undo", icon=":material/undo:", help="Undo (Ctrl+Z)", on_click=actions.undo,
                  disabled=not h.can_undo, type="tertiary", shortcut=SHORTCUTS["undo"])
        st.button("", key="tb_redo", icon=":material/redo:", help="Redo (Ctrl+Shift+Z)", on_click=actions.redo,
                  disabled=not h.can_redo, type="tertiary", shortcut=SHORTCUTS["redo"])
        _sep()
        st.button("", key="tb_zoom_out", icon=":material/zoom_out:", help="Zoom out (O)",
                  on_click=actions.zoom, args=(-1,), disabled=not has_image or u.zoom <= 1.0, type="tertiary",
                  shortcut=SHORTCUTS["zoom_out"])
        st.html(f'<div class="pp-zoom">{f"{u.zoom * 100:.0f}%" if has_image else "–"}</div>', width="content")
        st.button("", key="tb_zoom_in", icon=":material/zoom_in:", help="Zoom in (I)",
                  on_click=actions.zoom, args=(1,), disabled=not has_image or u.zoom >= canvas.ZOOM_LEVELS[-1],
                  type="tertiary", shortcut=SHORTCUTS["zoom_in"])
        st.button("", key="tb_fit", icon=":material/fit_screen:", help="Fit image to window (F)",
                  on_click=actions.zoom_fit, disabled=not has_image or u.zoom == 1.0, type="tertiary",
                  shortcut=SHORTCUTS["fit"])
        _sep()
        st.download_button(
            "Export CSV", data=csv_text, file_name=export.file_name(asset.name if asset else None), mime="text/csv",
            key="export_btn", icon=":material/download:", disabled=problem is not None,
            help=problem or "Download all datasets as CSV (assignment format)", on_click=actions.on_export,
            type="primary")


# --------------------------------------------------------------------------- left explorer
def explorer() -> None:
    d, u, asset = state.doc(), state.ui(), state.image()
    with st.container(key="explorer", gap=None):
        st.html('<div class="pp-section">Project</div>')
        st.html(f'<div class="pp-file"><span class="material-symbols-rounded pp-fileicon">image</span>'
                f'{esc(asset.name)}</div><div class="pp-meta">{esc(imaging.describe(asset.info))}</div>')
        if asset.info.n_frames > 1:
            state.sync_widget("frame_select", asset.frame + 1)
            st.selectbox("Frame / page", list(range(1, asset.info.n_frames + 1)), key="frame_select",
                         on_change=actions.on_frame_change)
        st.html('<div class="pp-divider"></div><div class="pp-section">Datasets</div>')
        for ds in d.datasets:
            with st.container(horizontal=True, key=f"dsrow_{ds.id}", vertical_alignment="center", gap=None):
                state.sync_widget(f"dsvis_{ds.id}", ds.visible)
                st.checkbox(f"Show {ds.name}", key=f"dsvis_{ds.id}", label_visibility="collapsed",
                            on_change=actions.toggle_visible, args=(ds.id,),
                            help="Show or hide this dataset's markers (hidden data is still exported)")
                st.button(ds.name, key=f"dsbtn_{ds.id}", on_click=actions.select_dataset, args=(ds.id,),
                          type="primary" if ds.id == u.active_dataset else "tertiary", width="stretch")
                st.html(f'<div class="pp-count">{len(ds.points)}</div>', width="content")
        st.button("Add dataset", key="add_dataset", icon=":material/add:", on_click=actions.add_dataset,
                  type="tertiary")
        status, label, detail = calibration_status(d)
        icon = {"ok": "check_circle", "progress": "pending", "none": "radio_button_unchecked",
                "invalid": "error"}[status]
        with st.container(key="calsummary", gap=None):
            st.html(f'<div class="pp-section">Calibration</div>'
                    f'<div class="pp-calstate {status}"><span class="material-symbols-rounded">{icon}</span>'
                    f'{esc(label)}</div><div class="pp-meta-sans">{esc(detail)}</div>')


# --------------------------------------------------------------------------- central workspace
def workspace() -> None:
    d, u = state.doc(), state.ui()
    layout = state.current_layout()
    base, image_format = state.base_bitmap(layout)
    v = layout.view

    def visible(px: float, py: float) -> bool:
        return v.x0 <= px <= v.x0 + v.cw and v.y0 <= py <= v.y0 + v.ch

    markers = []
    for ds in d.datasets:
        if not ds.visible:
            continue
        for pt in ds.points:
            if visible(pt.px, pt.py):
                bx, by = canvas.original_to_backdrop(layout, pt.px, pt.py)
                markers.append(imaging.MarkerSpec(bx, by, ds.marker, ds.color, selected=pt.id == u.selected_point))
    refs = []
    if u.show_refs:
        for i, r in enumerate(d.refs):
            if r.placed and visible(r.px, r.py):
                bx, by = canvas.original_to_backdrop(layout, r.px, r.py)
                refs.append(imaging.ReferenceSpec(bx, by, REF_SHORT[i]))
    bitmap = imaging.draw_overlay(base, markers, refs)
    with st.container(key="workspace", gap=None):
        streamlit_image_coordinates(
            bitmap, key=actions.CANVAS_KEY, width="stretch",
            cursor="grab" if u.tool == TOOL_PAN else ("pointer" if u.tool == TOOL_SELECT else "crosshair"),
            click_and_drag=u.tool == TOOL_PAN, on_click=actions.on_canvas,
            image_format=image_format, png_compression_level=3, jpeg_quality=90,
        )


# --------------------------------------------------------------------------- bottom data table
def datapanel() -> None:
    d, u = state.doc(), state.ui()
    result = model.calibration(d)
    with st.container(key="datapanel", gap=None):
        with st.container(horizontal=True, key="datahead", vertical_alignment="center", gap=None):
            st.html('<div class="pp-section pp-datalabel">Data</div>', width="content")
            if d.datasets:
                names = {ds.id: f"{ds.name}  ({len(ds.points)})" for ds in d.datasets}
                state.sync_widget("table_tabs", u.active_dataset)
                st.segmented_control("Dataset", list(names), key="table_tabs", format_func=names.get,
                                     label_visibility="collapsed", required=True, on_change=actions.on_table_tab)
        ds = model.get_dataset(d, u.active_dataset) if u.active_dataset is not None else None
        if ds is None:
            st.html('<div class="pp-empty-table">No dataset. Use <b>Add dataset</b> in the explorer.</div>')
            return
        if not ds.points:
            hint = ("Calibrate first (three reference points), then click data points with the Digitize tool."
                    if not result.valid else f"Click on the graph with the Digitize tool to add points to "
                                             f"'{ds.name}'.")
            st.html(f'<div class="pp-empty-table">{esc(hint)}</div>')
            return
        sig = u.display_sig
        frame = pd.DataFrame({
            "n": range(1, len(ds.points) + 1),
            "x": [p.x for p in ds.points],
            "y": [p.y for p in ds.points],
            "px": [p.px for p in ds.points],
            "py": [p.py for p in ds.points],
        })
        row_ids = [p.id for p in ds.points]
        key = f"table_{ds.id}_{u.editor_version}"
        st.data_editor(
            frame, key=key, hide_index=True, num_rows="delete", height=190, row_height=24, width="stretch",
            disabled=["n", "px", "py"] if result.valid else True,
            column_config={
                "n": st.column_config.NumberColumn("#", width=40, format="%d"),
                "x": st.column_config.NumberColumn(d.x_label, format=f"%.{sig}g", width=280,
                                                   help="Editable: type a value to move the marker"),
                "y": st.column_config.NumberColumn(d.y_label, format=f"%.{sig}g", width=280,
                                                   help="Editable: type a value to move the marker"),
                "px": st.column_config.NumberColumn("px X", width=90, format="%.1f"),
                "py": st.column_config.NumberColumn("px Y", width=90, format="%.1f"),
            },
            on_change=actions.on_table_commit, args=(key, ds.id, row_ids),
        )


# --------------------------------------------------------------------------- right inspector
def _ref_header(i: int, ref: model.Reference) -> None:
    cls = "" if ref.placed else " pending"
    ok = '<span class="material-symbols-rounded ok">check_circle</span>' if ref.placed else \
        '<span class="material-symbols-rounded wait">radio_button_unchecked</span>'
    st.html(f'<div class="pp-ref{cls}"><span class="tri"></span>{esc(cal.REF_LABELS[i])}{ok}</div>')


def inspector() -> None:
    d, u = state.doc(), state.ui()
    result = model.calibration(d)
    calibrating = u.tool == TOOL_CALIBRATE and not result.valid
    with st.container(key="inspector", gap=None):
        st.html(f'<div class="pp-section">{"Calibration" if calibrating else "Properties"}</div>')
        if calibrating:
            nxt = model.next_reference_index(d)
            if nxt is not None:
                title, body = f"Click to place {REF_SHORT[nxt]}", REF_HINTS[nxt]
            else:
                title, body = "Enter the reference values", (result.errors[0] if result.errors else "")
            st.html(f'<div class="pp-banner"><b>{esc(title)}</b><span>{esc(body)}</span></div>')

        # ---- Axes
        st.html('<div class="pp-subsection">Axes</div>')
        state.sync_widget("axis_x_label", d.x_label)
        st.text_input("X label", key="axis_x_label", on_change=actions.set_label, args=("x",), max_chars=80)
        state.sync_widget("axis_y_label", d.y_label)
        st.text_input("Y label", key="axis_y_label", on_change=actions.set_label, args=("y",), max_chars=80)
        c1, c2 = st.columns(2, gap="small")
        with c1:
            state.sync_widget("axis_x_scale", d.x_scale)
            st.selectbox("X scale", cal.SCALES, key="axis_x_scale", format_func=actions.scale_label,
                         on_change=actions.set_scale, args=("x",))
        with c2:
            state.sync_widget("axis_y_scale", d.y_scale)
            st.selectbox("Y scale", cal.SCALES, key="axis_y_scale", format_func=actions.scale_label,
                         on_change=actions.set_scale, args=("y",))

        # ---- Calibration references
        st.html('<div class="pp-divider"></div><div class="pp-subsection">'
                f'{"Reference Points" if calibrating else "Calibration Points"}</div>')
        for i, ref in enumerate(d.refs):
            _ref_header(i, ref)
            c1, c2 = st.columns(2, gap="small")
            placeholders = (("", ""), ("", "= P1 Y"), ("= P1 X", ""))[i]
            for col, axis, ph in ((c1, "x", placeholders[0]), (c2, "y", placeholders[1])):
                with col:
                    key = f"ref_{i}_{axis}"
                    state.sync_widget(key, ref.x_text if axis == "x" else ref.y_text)
                    st.text_input(axis.upper(), key=key, on_change=actions.set_reference_text, args=(i, axis),
                                  disabled=not ref.placed, placeholder=ph if ref.placed else "—")
            if ref.placed:
                with st.container(horizontal=True, key=f"refpx_{i}", vertical_alignment="center", gap=None):
                    st.html(f'<div class="pp-px">px: {ref.px:.1f}, {ref.py:.1f}</div>', width="stretch")
                    st.button("Re-place", key=f"ref_replace_{i}", on_click=actions.replace_reference, args=(i,),
                              type="tertiary", help=f"Remove {REF_SHORT[i]} and click the image to place it again")
            else:
                st.html('<div class="pp-px">Click image to place</div>')
        if calibrating:
            placed = result.placed
            st.html(f'<div class="pp-progress"><div style="width:{placed / 3 * 100:.1f}%"></div></div>'
                    f'<div class="pp-progress-label">{placed} of 3 points placed</div>')
        if result.placed == 3:
            for msg in result.errors:
                st.html(f'<div class="pp-msg-error">✖ {esc(msg)}</div>')
        for msg in result.warnings:
            st.html(f'<div class="pp-msg-warn">⚠ {esc(msg)}</div>')
        if result.valid:
            st.html('<div class="pp-msg-ok">✔ Calibration valid</div>')
        st.button("Recalibrate", key="recalibrate", on_click=actions.recalibrate, width="stretch",
                  disabled=not any(r.placed for r in d.refs),
                  help="Clear the three reference positions (values are kept) and place them again")

        # ---- Active dataset
        ds = model.get_dataset(d, u.active_dataset) if u.active_dataset is not None else None
        if ds is not None:
            st.html('<div class="pp-divider"></div><div class="pp-subsection">Active Dataset</div>')
            state.sync_widget("ds_name", ds.name)
            st.text_input("Name", key="ds_name", on_change=actions.rename_active, max_chars=model.MAX_NAME_LENGTH)
            c1, c2 = st.columns(2, gap="small")
            with c1:
                state.sync_widget("ds_color", ds.color)
                st.color_picker("Colour", key="ds_color", on_change=actions.recolour_active)
            with c2:
                st.html(f'<div class="pp-field-label">Points</div><div class="pp-readonly">{len(ds.points)}</div>')
            c1, c2 = st.columns(2, gap="small")
            c1.button("Rename", key="ds_rename", on_click=actions.rename_active, width="stretch",
                      help="Apply the name typed above")
            c2.button("Delete", key="ds_delete", on_click=actions.request_delete_active, width="stretch",
                      help="Delete this dataset (Undo restores it)")

        # ---- Selected point
        found = model.find_point(d, u.selected_point) if u.selected_point is not None else None
        if found is not None:
            sds, pt = found
            idx = sds.points.index(pt) + 1
            st.html('<div class="pp-divider"></div><div class="pp-subsection">Selected Point</div>'
                    f'<div class="pp-selected"><span class="dot" style="background:{esc(sds.color)}"></span>'
                    f'{esc(sds.name)} #{idx}</div>'
                    f'<div class="pp-px">{esc(d.x_label)}: {fmt(pt.x, u.display_sig)}<br>'
                    f'{esc(d.y_label)}: {fmt(pt.y, u.display_sig)}<br>px: {pt.px:.1f}, {pt.py:.1f}</div>')
            st.button("Delete point", key="pt_delete", on_click=actions.delete_selected_point, width="stretch",
                      shortcut="Delete")


# --------------------------------------------------------------------------- status bar
def statusbar() -> None:
    d, u, asset = state.doc(), state.ui(), state.image()
    if asset is None:
        st.html('<div class="pp-statusbar"><div class="seg">Ready — open an image to begin</div>'
                '<div class="seg right">No image loaded</div></div>')
        return
    result = model.calibration(d)
    colours = {TOOL_CALIBRATE: theme.CALIBRATION, TOOL_DIGITIZE: theme.BLUE_500, TOOL_SELECT: theme.CHARCOAL,
               TOOL_PAN: theme.MUTED}
    ds = model.get_dataset(d, u.active_dataset) if u.active_dataset is not None else None
    if result.valid:
        cal_text = f'<span style="color:{theme.SUCCESS}">OK</span>'
    elif result.placed < 3:
        cal_text = f'<span style="color:{theme.CALIBRATION}">{result.placed}/3</span>'
    else:
        cal_text = f'<span style="color:{theme.ERROR}">Invalid</span>'
    segs = [
        f'<div class="seg mode"><span class="dot" style="background:{colours[u.tool]}"></span>'
        f'{TOOL_NAMES[u.tool]}</div>',
        f'<div class="seg"><span class="k">Dataset:</span> {esc(ds.name) if ds else "—"}</div>',
        f'<div class="seg"><span class="k">Cal:</span> {cal_text}</div>',
        f'<div class="seg"><span class="k">Points:</span> {model.total_points(d)}</div>',
    ]
    if u.last_click is not None:
        px, py = u.last_click
        text = f'<span class="k">Click:</span> {px:.1f}, {py:.1f} px'
        if result.valid:
            x, y = result.transform.pixel_to_data(px, py)
            text += f' → {fmt(x, 5)}, {fmt(y, 5)}'
        segs.append(f'<div class="seg">{text}</div>')
    if u.tool == TOOL_CALIBRATE and not result.valid:
        nxt = model.next_reference_index(d)
        hint = f"Click to place {REF_SHORT[nxt]} ({cal.REF_LABELS[nxt].split()[1]})" if nxt is not None \
            else "Enter the reference values in the inspector"
        segs.append(f'<div class="seg hint">{esc(hint)}</div>')
    zoom = f" · {u.zoom * 100:.0f}%" if u.zoom != 1.0 else ""
    segs.append(f'<div class="seg right">{asset.info.width} × {asset.info.height}{zoom}</div>')
    st.html(f'<div class="pp-statusbar">{"".join(segs)}</div>')


# --------------------------------------------------------------------------- upload (empty) state
def empty_state() -> None:
    with st.container(key="emptystate", gap=None):
        _, mid, _ = st.columns([1, 1.25, 1])
        with mid:
            st.html('<div class="pp-drop-title"><span class="material-symbols-rounded">image</span>'
                    '<b>Drop image file here</b><span>or click <i>Browse files</i>, or use '
                    '<u>File → Open</u></span><small>Supported formats: PNG, JPG, GIF, TIFF '
                    '(colour or greyscale)</small></div>')
            key = actions.uploader_key("main")
            st.file_uploader("Open a graph image", type=UPLOAD_TYPES, key=key, label_visibility="collapsed",
                             on_change=actions.on_upload, args=(key,))
            st.html('<div class="pp-getting-started"><span class="material-symbols-rounded">info</span><div>'
                    '<b>Getting Started</b><br>1. Upload a graph image<br>'
                    '2. Calibrate by marking 3 reference points on known axis values<br>'
                    '3. Click on data points to digitize their coordinates<br>'
                    '4. Export your data as CSV</div></div>')


# --------------------------------------------------------------------------- dialogs
# Dialog buttons act in the dialog body and then call st.rerun(): that is what closes a
# Streamlit dialog. A click returns True only on the run it happened in, so the action
# still runs exactly once per click.
@st.dialog("Open image", on_dismiss=actions.close_open_dialog)
def _open_dialog() -> None:
    st.caption("PNG, JPG, GIF or TIFF, colour or greyscale. Multi-page files open on the first page.")
    key = actions.uploader_key("dialog")
    if st.file_uploader("Image file", type=UPLOAD_TYPES, key=key) is not None:
        actions.on_upload(key)
        st.rerun()


def _confirm_buttons(prefix: str, ok_label: str, on_cancel, on_ok) -> None:
    c1, c2 = st.columns(2)
    if c1.button("Cancel", key=f"{prefix}_cancel", width="stretch"):
        on_cancel()
        st.rerun()
    if c2.button(ok_label, key=f"{prefix}_ok", type="primary", width="stretch"):
        on_ok()
        st.rerun()


@st.dialog("Replace current project?", on_dismiss=actions.cancel_replace)
def _replace_dialog() -> None:
    st.write("Opening a new image starts a new project. The current calibration and all digitized points "
             "will be discarded. Export the CSV first if you need it.")
    _confirm_buttons("rep", "Replace", actions.cancel_replace, actions.confirm_replace)


@st.dialog("New project?", on_dismiss=actions.cancel_new_project)
def _new_dialog() -> None:
    st.write("This closes the image and discards the calibration and all datasets. "
             "Export the CSV first if you need it.")
    _confirm_buttons("new", "Close project", actions.cancel_new_project, actions.confirm_new_project)


@st.dialog("Delete dataset?", on_dismiss=actions.cancel_delete)
def _delete_dialog() -> None:
    u = state.ui()
    ds = model.get_dataset(state.doc(), u.pending_delete)
    st.write(f"Delete **{ds.name}** and its {len(ds.points)} point{'s' if len(ds.points) != 1 else ''}? "
             "Undo (Ctrl+Z) restores it.")
    _confirm_buttons("del", "Delete", actions.cancel_delete, actions.confirm_delete)


HELP = {
    "start": ("Getting started", """
1. **Open** a graph image (File → Open, the folder button, or drag it onto the window).
2. **Calibrate** (tool K). Click three reference points and type their axis values in the inspector:
   - **P1 Origin**: the axis origin, or any point whose X and Y you know.
   - **P2 X-ref**: a labelled tick on the X axis. Its Y defaults to P1's Y.
   - **P3 Y-ref**: a labelled tick on the Y axis. Its X defaults to P1's X.

   Set each axis to *Linear* or *Log₁₀* first. On log axes, type the printed values (10, 100), not exponents.
3. **Digitize** (tool D). Click data points; they are added to the active dataset, in click order.
   **Add dataset** creates a new named series with its own colour and marker.
4. Name the X and Y values in the inspector, then **Export CSV**.
"""),
    "calibration": ("Calibration guide", """
PlotPoint fits an **affine transform** through the three references, so moderately **rotated or skewed
scans** are handled without straightening the image.

- Place the references as far apart as possible, for best accuracy.
- Zoom in (I) before clicking a reference for sub-pixel precision.
- **Re-place** moves a single reference; **Recalibrate** clears all three (typed values are kept).
- Errors (red) block calibration. Warnings (amber) point out unusual but possible set-ups, such as an
  X axis that increases to the left.
- Perspective distortion (a photo taken at an angle) is not corrected by an affine transform.
"""),
    "shortcuts": ("Keyboard shortcuts", """
| Key | Action |
|---|---|
| V / K / D / H | Select / Calibrate / Digitize / Pan tool |
| Ctrl+Z / Ctrl+Shift+Z | Undo / Redo |
| I / O / F | Zoom in / Zoom out / Fit |
| Delete | Delete the selected point |

Shortcuts are ignored while typing in a text box. On macOS, Ctrl also works as Cmd.
"""),
    "about": ("About PlotPoint", f"""
**PlotPoint v{__version__}**: a scientific plot digitizer.
NE111 Engineering Term Project, University of Waterloo.

Built with Python and Streamlit. The CSV keeps click order and full numeric precision, in the
assignment's two-header-row format: dataset names in row 1, X/Y axis names in row 2.
"""),
}


@st.dialog("Help", width="medium", on_dismiss=actions.close_help)
def _help_dialog(topic: str) -> None:
    title, body = HELP[topic]
    st.markdown(f"#### {title}")
    st.markdown(body)


def dialogs() -> None:
    u = state.ui()
    if u.pending_upload is not None:
        _replace_dialog()
    elif u.confirm_new:
        _new_dialog()
    elif u.pending_delete is not None:
        _delete_dialog()
    elif u.show_open_dialog:
        _open_dialog()
    elif u.show_help:
        _help_dialog(u.show_help)


def toasts() -> None:
    icons = {"success": ":material/check_circle:", "error": ":material/error:", "warning": ":material/warning:",
             "info": ":material/info:"}
    for level, text in state.pop_messages():
        st.toast(text, icon=icons.get(level), duration="long" if level in ("error", "warning") else "short")
