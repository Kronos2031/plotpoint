"""PlotPoint - scientific plot digitizer (NE111 Engineering Term Project, University of Waterloo).

Single-page Streamlit application. Run locally with:   streamlit run app.py

How the page is built (top to bottom, matching the design artboards):

    menu bar   File / Edit / View / Tools / Help                 panels.menubar
    toolbar    open, tools, undo/redo, zoom, Export CSV           panels.toolbar
    ┌──────────┬──────────────────────────────┬────────────┐
    │ explorer │ canvas (click to calibrate / │ inspector  │
    │ project, │ digitize, drag to pan)       │ axes,      │
    │ datasets,│──────────────────────────────│ calibration│
    │ cal. sum.│ coordinate table (editable)  │ dataset    │
    └──────────┴──────────────────────────────┴────────────┘
    status bar tool · dataset · calibration · points · image size panels.statusbar

Data flow: every widget has a callback in plotpoint/actions.py that changes the
state in plotpoint/state.py; this script then renders that state. The maths
(calibration, CSV export, image decoding) lives in separately tested modules:
plotpoint/calibration.py, model.py, history.py, export.py, imaging.py, canvas.py.
"""

import streamlit as st

from plotpoint import panels, state, theme

st.set_page_config(page_title="PlotPoint", page_icon=":material/scatter_plot:", layout="wide",
                   initial_sidebar_state="collapsed")
state.init()

doc, asset = state.doc(), state.image()
st.html(theme.app_css(
    dataset_colours={ds.id: ds.color for ds in doc.datasets},
    tab_colours=[ds.color for ds in doc.datasets],
))

panels.menubar(has_image=asset is not None)
panels.toolbar(has_image=asset is not None)

if asset is None:
    panels.empty_state()                     # Artboard 1: Upload
else:
    left, centre, right = st.columns([200, 1008, 232], gap=None)
    with left:
        panels.explorer()                    # project, datasets, calibration summary
    with centre:
        panels.workspace()                   # Artboards 2-3: canvas
        panels.datapanel()                   # coordinate table
    with right:
        panels.inspector()                   # axes, calibration, active dataset

panels.statusbar()
panels.dialogs()
panels.toasts()
