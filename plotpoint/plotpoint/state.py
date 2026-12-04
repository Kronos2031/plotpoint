"""Session state: the single source of truth, and the only module that touches st.session_state
for application data.

Four objects live in ``st.session_state``:

* ``pp_doc``      Document     - undoable project data (axes, calibration, datasets, points)
* ``pp_history``  History      - undo/redo snapshots of the Document
* ``pp_ui``       UIState      - non-undoable UI state (tool, active dataset, zoom, ...)
* ``pp_image``    ImageAsset   - the uploaded file's bytes and metadata (or None)

Rule: widget callbacks change these objects; the script body only reads them
and renders. Streamlit runs callbacks once per user event, before the body,
so a rerun can never apply the same change twice.
"""

from __future__ import annotations

import copy
import hashlib
from dataclasses import dataclass, field

import streamlit as st
from PIL import Image

from . import canvas, imaging, model
from .history import History

KEY_DOC, KEY_HISTORY, KEY_UI, KEY_IMAGE = "pp_doc", "pp_history", "pp_ui", "pp_image"

TOOL_SELECT, TOOL_CALIBRATE, TOOL_DIGITIZE, TOOL_PAN = "select", "calibrate", "digitize", "pan"
TOOL_NAMES = {TOOL_SELECT: "Select", TOOL_CALIBRATE: "Calibrate", TOOL_DIGITIZE: "Digitize", TOOL_PAN: "Pan"}
DISPLAY_PRECISIONS = (4, 6, 8, 10)  # significant figures shown in the data table (CSV is always full precision)


@dataclass
class UIState:
    tool: str = TOOL_CALIBRATE
    active_dataset: int | None = None
    selected_point: int | None = None
    zoom: float = 1.0
    centre: tuple[float, float] | None = None
    last_event_ts: object = None  # unix_time of the last processed canvas event
    last_click: tuple[float, float] | None = None  # original pixels of the last canvas click
    editor_version: int = 0  # rotated after every table commit / document change
    uploader_version: int = 0  # rotated to clear file uploaders
    show_refs: bool = True
    display_sig: int = 6
    show_open_dialog: bool = False
    show_help: str | None = None  # "start" | "shortcuts" | "calibration" | "about"
    pending_upload: dict | None = None  # {"data", "name", "frame"} awaiting confirmation
    pending_delete: int | None = None  # dataset id awaiting confirmation
    confirm_new: bool = False
    messages: list[tuple[str, str]] = field(default_factory=list)  # (level, text) shown next render


@dataclass
class ImageAsset:
    data: bytes
    sha: str
    name: str
    frame: int
    info: imaging.ImageInfo


# --------------------------------------------------------------------------- bootstrap & access
def init() -> None:
    if KEY_DOC not in st.session_state:
        st.session_state[KEY_DOC] = model.new_document()
        st.session_state[KEY_HISTORY] = History()
        st.session_state[KEY_UI] = UIState()
        st.session_state[KEY_IMAGE] = None
        repair_ui()


def doc() -> model.Document:
    return st.session_state[KEY_DOC]


def history() -> History:
    return st.session_state[KEY_HISTORY]


def ui() -> UIState:
    return st.session_state[KEY_UI]


def image() -> ImageAsset | None:
    return st.session_state[KEY_IMAGE]


def notify(text: str, level: str = "info") -> None:
    """Queue a message; it is shown as a toast in the next render."""
    ui().messages.append((level, text))


def pop_messages() -> list[tuple[str, str]]:
    messages = list(ui().messages)
    ui().messages.clear()
    return messages


def sync_widget(key: str, value) -> None:
    """Make a widget show the model's value. Must be called BEFORE the widget is created."""
    st.session_state[key] = value


# --------------------------------------------------------------------------- mutations
def commit(change, *args, success: str | None = None) -> model.Document | None:
    """Apply ``change(work_doc, *args)`` to a copy; on success make it current and undoable.

    Returns the new document, or None if the change was rejected (ModelError),
    in which case nothing at all is modified.
    """
    current = doc()
    was_valid = model.calibration(current).valid
    work = copy.deepcopy(current)
    try:
        change(work, *args)
    except model.ModelError as exc:
        notify(str(exc), "error")
        ui().editor_version += 1  # rebuild the table so a rejected edit visibly reverts
        return None
    history().push(current)
    st.session_state[KEY_DOC] = work
    _after_document_change(was_valid)
    if success:
        notify(success, "success")
    return work


def undo() -> None:
    previous = history().undo(doc())
    if previous is not None:
        was_valid = model.calibration(doc()).valid
        st.session_state[KEY_DOC] = previous
        _after_document_change(was_valid)


def redo() -> None:
    nxt = history().redo(doc())
    if nxt is not None:
        was_valid = model.calibration(doc()).valid
        st.session_state[KEY_DOC] = nxt
        _after_document_change(was_valid)


def _after_document_change(was_valid: bool) -> None:
    u = ui()
    u.editor_version += 1  # the data table must be rebuilt from the model
    now_valid = model.calibration(doc()).valid
    if u.tool == TOOL_CALIBRATE and now_valid and not was_valid:
        u.tool = TOOL_DIGITIZE
        notify("Calibration complete. Click data points to digitize them.", "success")
    repair_ui()


def repair_ui() -> None:
    """Keep UI references valid after any document change (e.g. undo of a dataset)."""
    d, u = doc(), ui()
    ids = [ds.id for ds in d.datasets]
    if u.active_dataset not in ids:
        u.active_dataset = ids[0] if ids else None
    if u.selected_point is not None and model.find_point(d, u.selected_point) is None:
        u.selected_point = None
    if u.tool == TOOL_DIGITIZE and not model.calibration(d).valid:
        u.tool = TOOL_CALIBRATE


def start_project(data: bytes, name: str, frame: int = 0) -> bool:
    """Replace the project with a new image. Returns False (and notifies) if the image is unusable."""
    sha = sha_of(data)
    try:
        _, info = get_frame(sha, frame, data)
    except imaging.ImageLoadError as exc:
        notify(str(exc), "error")
        return False
    st.session_state[KEY_IMAGE] = ImageAsset(data=data, sha=sha, name=name, frame=frame, info=info)
    st.session_state[KEY_DOC] = model.new_document()
    history().clear()
    old = ui()
    st.session_state[KEY_UI] = UIState(
        uploader_version=old.uploader_version + 1, editor_version=old.editor_version + 1,
        show_refs=old.show_refs, display_sig=old.display_sig, last_event_ts=old.last_event_ts,
        messages=old.messages,
    )
    repair_ui()
    kind = "grayscale" if info.is_grayscale else "colour"
    notify(f"Loaded {name} ({info.width} × {info.height}, {info.format}, {kind}). "
           "Calibrate: click the axis origin to place P1.", "success")
    return True


def close_project() -> None:
    old = ui()
    st.session_state[KEY_IMAGE] = None
    st.session_state[KEY_DOC] = model.new_document()
    history().clear()
    st.session_state[KEY_UI] = UIState(uploader_version=old.uploader_version + 1,
                                       editor_version=old.editor_version + 1,
                                       show_refs=old.show_refs, display_sig=old.display_sig,
                                       last_event_ts=old.last_event_ts)
    repair_ui()


def sha_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------- cached image work
@st.cache_resource(max_entries=6, show_spinner=False)
def get_frame(sha: str, frame: int, _data: bytes) -> tuple[Image.Image, imaging.ImageInfo]:
    """Decoded RGB frame, cached by content hash (never mutated by callers)."""
    return imaging.load_frame(_data, frame)


@st.cache_resource(max_entries=24, show_spinner=False)
def _render_base(sha: str, frame: int, geometry: tuple, _image: Image.Image) -> tuple[Image.Image, str]:
    view = canvas.View(*geometry[:4])
    layout = canvas.Layout(view, *geometry[4:])
    base = imaging.render_base(_image, layout)
    return base, imaging.display_format(base)


def current_layout() -> canvas.Layout | None:
    asset = image()
    if asset is None:
        return None
    u = ui()
    view = canvas.make_view(asset.info.width, asset.info.height, u.zoom, u.centre)
    return canvas.make_layout(view)


def base_bitmap(layout: canvas.Layout) -> tuple[Image.Image, str]:
    """Marker-free canvas bitmap for this layout and the format to send it in (PNG or JPEG)."""
    asset = image()
    rgb, _ = get_frame(asset.sha, asset.frame, asset.data)
    v = layout.view
    geometry = (v.x0, v.y0, v.cw, v.ch, layout.bw, layout.bh, layout.ox, layout.oy, layout.rw, layout.rh)
    return _render_base(asset.sha, asset.frame, geometry, rgb)
