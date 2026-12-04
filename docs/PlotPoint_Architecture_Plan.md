# PlotPoint — Engineering Architecture & Implementation Plan

NE111 Engineering Project · University of Waterloo
Status: **Architecture proposal, awaiting approval. No implementation code has been written.**
Date: 2026-12-04

---

## 0. Pre-Flight Analysis

### 0.1 Core objective
Turn the five-artboard Claude Design handoff into a buildable plan for a single-page Python/Streamlit application that digitizes data points from an uploaded graph image. The app must calibrate the axes from three reference points (linear, log or semi-log, tolerant of rotation), let users collect several named, colour-coded datasets, edit them and undo mistakes, and export a CSV in the assignment's exact two-header-row format. It is deployed to Streamlit Community Cloud, and `app.py` must be inspectable on LEARN.

### 0.2 What was inspected (evidence base)

| Source | Status | Notes |
|---|---|---|
| `Upload.dc.html` (1440×900) | Read in full | Empty state: menu bar, toolbar (only Open enabled), drop zone, Getting Started panel, status bar. |
| `Calibration.dc.html` (1440×1024) | Read in full | P1, P2 placed, P3 pending; inspector with X/Y labels, X/Y scale selects, **six** reference-value fields (X and Y for each of P1–P3); progress bar; status bar with live cursor readout. |
| `Main.dc.html` (1440×1024) | Read in full | Digitize mode: 3 datasets (circle, square, diamond markers), bottom table with dataset tabs and columns `# / X / Y / px X / px Y / ×`, inspector (axes, read-only calibration, Recalibrate, active dataset name/colour/points, Rename/Delete). |
| `DesignSystem.dc.html` | Read in full | Colour tokens, typography scale, spacing constants, button/row/marker states, principles. |
| `Handoff.dc.html` | Read in full | Proposed state keys, layout mapping, affine math, CSV code, interaction spec, formats, deployment. |
| `canvas.json` | Read | User flow: Upload → Calibrate → Digitize → Export. |
| **NE111 assignment PDF** | **Not provided** | Not in the zip or anywhere in this session. See §0.5. |
| **Existing code repository** | **None exists** | Working directory is empty and not a git repo; the zip contains only design files and the design-preview JS runtime. The repository will be created from scratch in M1. |

Technical facts verified in this session (not assumed):
- **Streamlit 1.68.0** is current. It provides `st.button(shortcut=…)`, `st.container(horizontal=True, key=…)` (emits CSS class `st-key-<key>`), `st.popover`, `st.dialog`, `st.segmented_control`, `st.data_editor(num_rows="delete", on_change=…)`, `st.fragment` and `st.components.v2`.
- Shortcut keys **`C` and `R` are reserved** by Streamlit, and punctuation keys are unsupported.
- `theme.font` / `theme.codeFont` accept `"Name:<Google Fonts URL>"`, so IBM Plex Sans and JetBrains Mono load natively.
- **`streamlit-image-coordinates` 0.4.1**: source read in full. On click it returns `{x, y, width, height, unix_time}`, where `x, y` are `MouseEvent.offsetX/Y` and `width, height` are the *displayed* `<img>` size, both in CSS pixels. It supports `click_and_drag=True`, which returns `x1,y1,x2,y2`, plus `on_click` callbacks, a `cursor` style, and `width="stretch"|"content"|int`. It has **no hover events and no built-in zoom or pan**.
- Calibration maths checked numerically on a synthetic, **7°-rotated, semi-log** graph: pixel→data error ≈ 1.8×10⁻¹⁵ (absolute x, relative y); data→pixel round-trip error ≈ 6×10⁻¹⁴ px; collinear references give det = 0, which is detectable.
- Pillow pitfall reproduced: a 16-bit TIFF (`I;16`) passed through a naive `convert("RGB")` keeps only **65 distinct levels** of a full gradient. Explicit normalisation is mandatory.

### 0.3 Implicit requirements
1. **Rerun idempotency.** Streamlit re-executes the whole script on every interaction, and the click component re-returns its last value every time. Without a guard, every rerun would add the same point again.
2. Pixel coordinates must be stored in **original-image space**, independent of display size, zoom, pan, browser window or device pixel ratio.
3. Points keep their **pixel position as ground truth**, so a recalibration or an axis-scale change recomputes every data coordinate correctly.
4. Calibration input must reject non-numeric values, values ≤ 0 on log axes, and collinear or coincident reference geometry, with **clear inline messages** (the Ease-of-use rubric is worth 25 points).
5. CSV must survive dataset names and labels containing commas, quotes or Unicode (e.g. "Absorbance (µm)"), and datasets of **unequal length**.
6. Dataset IDs, colours and marker shapes must be **assigned once and never recomputed**, so deleting dataset 2 doesn't recolour dataset 3.
7. Dataset names must be unique and non-empty, because CSV row 1 is the only thing that identifies a dataset.
8. Every visible control works or is removed. This includes the design's menu bar, Redo button, dataset visibility checkbox, Select tool and status-bar readouts.
9. Animated GIFs and multi-page TIFFs must neither crash nor silently show a corrupted composite.
10. Images with EXIF orientation must be shown and digitized as the user sees them.
11. Large uploads must not exhaust the Community Cloud container's memory.
12. The app must stay usable without the bonus features. Bonuses are layered on afterwards.

### 0.4 Potential pitfalls
- Following the Handoff artboard literally would produce errors. It has **seven defects** (§2.1): wrong CSV header layout, `.3f` truncation that destroys log-axis precision, sorting not in your spec, a self-admittedly broken transform function, and a layout mapping that collapses the three-panel design into a sidebar.
- `st.data_editor` re-applies its stored edit deltas on every rerun unless the widget key is rotated after each commit. This is the most common cause of "ghost edits".
- Shortcut collisions: `C` is reserved. `Ctrl+Z` while a text box has focus should undo text, not points.
- Red/green dataset colours (#C0392B / #27AE60) are **not** colour-blind-safe, despite the design system's label. Marker shape must carry redundant identity.
- A three-point affine calibration cannot detect or correct perspective distortion. It must be documented, not over-claimed.

### 0.5 Clarification needed (gates implementation, not this plan)
This plan uses your written specification wherever the PDF would normally decide, and marks those decisions **[PDF-pending]**. Before the CSV golden tests are frozen (Milestone M2), I need:
1. **The NE111 assignment PDF.** Its CSV example is the reference for the byte-exact test. It also decides number formatting and point ordering, and may contain requirements not restated in your brief.
2. Answers to the open decisions in §13.

---

## 1. Requirement Traceability Matrix

Rubric categories: EU = Ease of use (25), AR = Appearance & readability (20), CD = Calibration & digitizing (15), DE = Datasets & editing (15), AX = Axis labels & CSV export (15), IU = Image upload (10), BN = Bonus (≤5).

| ID | Requirement | Source | Rubric | Implementation (module → mechanism) | Verification |
|---|---|---|---|---|---|
| R1 | Python + Streamlit | Brief | — | Whole app; `streamlit==1.68.0` pinned | Deploy check D1 |
| R2 | Single-page app | Brief, Handoff | EU | One `app.py`, no `pages/` directory, no `st.navigation` | Repo lint test T-REPO-1 |
| R3 | Upload PNG, JPG, GIF, TIFF | Brief | IU | `st.file_uploader(type=[png,jpg,jpeg,gif,tif,tiff])` → `imaging.decode()` checks the **real content** with Pillow, not just the extension | T-IMG-1…6 |
| R4 | Colour and grayscale | Brief | IU | `imaging.normalise_mode()`: L, LA, 1, P, PA, RGB, RGBA, CMYK, I;16, I, F → display-safe RGB; original mode recorded in metadata | T-IMG-7…12 |
| R5 | Name X and Y axes | Brief | AX | Inspector "Axes" → `X label`, `Y label` text inputs → `doc.axes.x_label/y_label`; used in table headers and CSV row 2 | T-CSV-2, T-UI-3 |
| R6 | Multiple named datasets from one image | Brief | DE | `doc.datasets` ordered list with stable IDs; explorer list + "Add dataset"; inspector Rename | T-MDL-1…6 |
| R7 | Linear, log, semi-log axes | Brief | CD | Independent `x_scale`, `y_scale` ∈ {linear, log10}; calibration in linearised space (§4) | T-CAL-3…8 |
| R8 | Somewhat rotated scans | Brief | CD | General 2-D affine (rotation, scale, shear, translation) from 3 references (§4) | T-CAL-9…11 (synthetic rotated images) |
| R9 | Show digitized points on original image | Brief | CD | `imaging.render_overlay()` draws markers at stored original-pixel positions, mapped through the viewport | T-CNV-4, E2E-3 |
| R10 | Consistent colour per dataset | Brief | AR/DE | Colour and marker shape assigned at creation from the design palette, stored on the dataset, never recomputed | T-MDL-7, T-MDL-8 |
| R11 | Undo points | Brief | DE | Snapshot undo/redo history (§6.4); toolbar Undo button with `Ctrl+Z` shortcut; Edit menu | T-HIS-1…8 |
| R12 | Delete datasets | Brief | DE | Inspector Delete with confirmation `st.dialog` if the dataset has points; undoable | T-MDL-4, T-HIS-5 |
| R13 | CSV in exact two-header-row format | Brief, PDF | AX | `export.build_csv()` (§8) | T-CSV-1…12 incl. golden bytes |
| R14 | Deployed to Streamlit Community Cloud | Brief | — | GitHub repo → share.streamlit.io (§10) | D1…D6 |
| R15 | `app.py` inspectable on LEARN + documented supporting files | Brief | — | Thin, commented `app.py`; README lists every file (§3.3) | Review checklist |
| B1 | Image zoom (bonus) | Brief | BN | Server-side viewport: zoom levels + Pan tool (drag) + Fit (§5.4) | T-CNV-5…8, E2E-5 |
| B2 | Real-time editable coordinate table moving markers (bonus) | Brief | BN | `st.data_editor` → commit callback → inverse transform → pixel update → marker moves (§6.5) | T-TBL-1…8, E2E-6 |
| D1 | Select tool: click point → highlight + delete | Handoff §5 | DE | Hit-test nearest marker within 8 display px; halo on canvas; "Sel" flag in table; Delete button/key | T-CNV-9, T-MDL-5 |
| D2 | Redo | Design toolbar | EU | Redo stack (§6.4); disabled when empty, as drawn | T-HIS-3 |
| D3 | Recalibrate | Main inspector | CD | Returns to Calibrate mode; points keep pixels; data recomputed when calibration is valid again | T-CAL-14 |
| D4 | Status bar: mode, dataset, cal status, points, coordinates, image size | Main/Cal | EU/AR | Fixed-position HTML bar rendered from state each run | T-UI-5 |
| D5 | Dataset visibility checkbox (in explorer rows) | Main | DE | Toggles marker drawing only; export unaffected **[decision §13-Q5]** | T-UI-6 |
| D6 | Menu bar File/Edit/View/Tools/Help | All artboards | EU | `st.popover` menus whose items call the same handlers as the toolbar | T-UI-7 |
| D7 | Calibration markers P1–P3 (amber triangles + dashed crosshair + labels) | Cal, DS | CD/AR | Drawn in overlay; pending point shown in the inspector as a grey triangle | T-CNV-4 |
| D8 | Auto-switch to Digitize once calibration completes | Handoff §5 | EU | Transition in the calibration commit handler | T-UI-4 |

Mandatory items (R1–R15) are scheduled before bonus items (B1, B2) in §12.

---

## 2. Design-to-Code Mapping

### 2.1 Defects found in the handoff, and the resolution adopted

| # | Location | Defect | Resolution |
|---|---|---|---|
| H1 | Handoff §4 CSV | Row 1 repeats the dataset name in **both** columns of each pair | Your spec wins: name in the first column of the pair, second header cell **blank** |
| H2 | Handoff §4 CSV | Formats values with `.3f` | Destroys log-axis data (0.0004 → `0.000`). Use shortest round-trip float formatting **[PDF-pending]** |
| H3 | Handoff §4 CSV | Sorts points by X | Not in your spec. Default to click (insertion) order **[decision §13-Q2]** |
| H4 | Handoff §3 | `pixel_to_real` computes `M @ vec`, comments "This is wrong", then recomputes | Replaced by the clean formulation in §4 |
| H5 | Handoff §2 | Puts **both** the explorer and the inspector in `st.sidebar` | Destroys the three-panel workstation layout. Use `st.columns` instead (§2.2) |
| H6 | Handoff §1 | Stores `affine_matrix` and an integer `active_dataset` index in state | Derived data goes stale, and an index shifts after a deletion. Compute the transform from calibration; use a stable dataset **ID** |
| H7 | Handoff §7 | `streamlit>=1.28.0` | Too old for `shortcut=`, keyed horizontal containers, `width=` parameters. Pin 1.68.0 |
| H8 | Design System §4 | Label says "Diamond (C)" but draws a triangle | The Main artboard draws diamonds. Use **diamond** |
| H9 | Design System §1 | Palette labelled "colour-blind-safe" | Red #C0392B vs green #27AE60 fails for deuteranopia. Keep the palette (design fidelity) and rely on **distinct marker shapes** for redundancy |
| H10 | Cal/Main status bar | Live hover "Cursor: 487, 312 px" | The click component has no hover events. Show **last click** pixel → data instead (§2.3) |

### 2.2 Region-by-region mapping

Page config: `st.set_page_config(layout="wide", page_title="PlotPoint", initial_sidebar_state="collapsed")`. **No sidebar is used.** Overall structure:

```
[ menu bar      ]  st.container(horizontal, key="menubar")    → popovers
[ toolbar       ]  st.container(horizontal, key="toolbar")    → icon buttons
[ explorer | canvas + data table | inspector ]  st.columns([200, 1008, 232])
[ status bar    ]  st.html, CSS position: fixed; bottom: 0
```
Column weights reproduce the design's 200 / flex / 232 px proportions at 1440 px. On narrow screens Streamlit stacks the columns, which degrades acceptably.

| Design element (artboard) | Streamlit implementation | Why this choice | Fidelity notes |
|---|---|---|---|
| **App frame / background** #E8E9EB, chrome #F0F1F2 | `.streamlit/config.toml` theme + one injected `<style>` block (`theme.py`) | Theme handles global colours and fonts. CSS handles density: reduced padding, 24 px inputs, 2–3 px radii | Streamlit's header, footer and toolbar hidden via `client.toolbarMode="minimal"` + CSS |
| **Menu bar** (28 px; File, Edit, View, Tools, Help; "PlotPoint v1.0") | `st.container(horizontal=True, key="menubar")` containing five `st.popover(type="tertiary")` | Popovers are the only native drop-down action containers | **File:** Open image (uploader), Export CSV, New project. **Edit:** Undo, Redo, Delete selected point, Clear active dataset. **View:** Zoom in/out/fit, Show calibration markers, Display precision. **Tools:** Select / Calibrate / Digitize / Pan. **Help:** Getting started, shortcuts, calibration limitations, about. Every item calls the same handler as its toolbar twin |
| **Toolbar** (32 px; 26×24 icon buttons; separators) | `st.container(horizontal=True, key="toolbar")`; `st.button(icon=":material/…:", type="tertiary", help=…, shortcut=…)` | Native buttons are accessible, keyboard-reachable and support shortcuts | Active tool rendered `type="primary"`; CSS via `.st-key-tool_*` recolours to the design's Blue-100/Blue-700 (Digitize/Select) or Amber (Calibrate) states. Disabled = Streamlit `disabled=True` styled to 35 % opacity |
| Open | Toolbar button opens a `st.dialog` with `st.file_uploader` | The uploader needs space; a dialog keeps the toolbar compact | |
| Select / Calibrate / Digitize | Three buttons writing `ui.tool` | | Digitize disabled until calibration is valid (as drawn) |
| **Pan (new)** | Fourth tool button (`:material/pan_tool:`) | Zoom without pan is unusable; the component's drag mode makes real panning possible | **Design addition**, justified by bonus B1 |
| Undo / Redo | Buttons with `shortcut="Ctrl+Z"` / `"Ctrl+Shift+Z"` | | Disabled when the corresponding stack is empty |
| Zoom out / % / Zoom in / Fit | Buttons + a `st.markdown` readout in JetBrains Mono | | Percentage relative to "fit" (Fit = 100 %) |
| Export CSV (primary blue) | `st.download_button(type="primary")` with data from `export.build_csv()` | Native download, no temp files | Disabled until ≥1 dataset has ≥1 point |
| **Left explorer** (200 px) | Column 1 inside `st.container(key="explorer")` | | |
| Project section (filename, "1200 × 800 · PNG · 342 KB") | `st.markdown` from `ImageAsset` metadata | | Frame/page selector appears only for multi-frame images (§7) |
| Dataset rows (visibility checkbox, colour dot, name, count; selected = Blue-100) | One row per dataset: `st.checkbox` (visibility) + a `st.button` whose label carries a colour dot, name and count | Buttons give whole-row click targets and a selected state via `type` | Selected row = primary type, restyled to Blue-100 |
| "+ Add dataset" | `st.button(type="tertiary")` | | New dataset becomes active |
| Calibration summary (status icon, "2 / 3 reference points set") | `st.markdown` with semantic colour | | States: Not started / In progress (amber) / Calibrated (green) / Invalid (red, with reason) |
| **Central canvas** (#D2D4D8 backdrop, white image card, crosshair cursor) | `streamlit_image_coordinates(rendered_png, key="canvas", width="content", cursor="crosshair", on_click=handle_canvas_event, click_and_drag=(tool=="pan"))` | See §5 for the evaluation | Markers drawn server-side on a display-resolution copy |
| Upload empty state (dashed drop zone, Getting Started) | When no image is loaded: full-width `st.file_uploader` restyled by CSS as the dashed drop zone, plus a Getting Started panel; explorer and inspector hidden | `st.file_uploader` already supports drag-and-drop | Matches the Upload artboard, which has no side panels |
| **Bottom data table** (190 px; dataset tabs; `#`, X, Y, px X, px Y, ×) | `st.segmented_control` (dataset tabs, synced to the active dataset) + `st.data_editor(height≈220, hide_index=True, num_rows="delete")` | `data_editor` is the only native editable grid; `num_rows="delete"` supplies the row-delete affordance | Before B2, value columns are `disabled`; B2 enables editing of X/Y. Grid cells are canvas-rendered and use the theme font, so **numbers cannot be forced into JetBrains Mono inside the grid**. Mitigation: fixed significant-figure format, right-aligned |
| **Right inspector** (232 px) | Column 3 inside `st.container(key="inspector")` | | |
| Axes: X label, Y label, X scale, Y scale | `st.text_input` ×2; `st.selectbox(["Linear","Log₁₀"])` ×2 | | Scale change = undoable action; recomputes all data coordinates |
| Instruction banner ("Click to place P3") | Amber `st.html` callout | | Text is driven by the next pending reference |
| Reference points P1 Origin / P2 X-ref / P3 Y-ref, each with X, Y inputs, pixel readout, status icon | Per point: a header row (triangle icon, name, ✓) + two `st.text_input`s (monospace via CSS) + `px: 64, 470` caption | `text_input` rather than `number_input`: accepts `1e-3`, allows blanks, no spinner step artefacts; validated on commit | P2-Y pre-fills from P1-Y and P3-X from P1-X (axis-aligned case); all six stay editable (§4.3). Inputs for points not yet placed are disabled, as drawn |
| Progress bar "2 of 3 points placed" | `st.progress(n/3)` restyled amber | | |
| Recalibrate | `st.button` → `ui.tool = "calibrate"`, unlocks inputs | | Inputs are read-only in Digitize mode, as drawn |
| Active Dataset: Name, Colour (#hex), Points, Rename, Delete | `st.text_input` + Rename button; `st.color_picker` (default from palette); read-only count; Delete (red) → confirmation `st.dialog` | | Colour edit is undoable |
| **Status bar** (22 px, mono 10 px) | `st.html` bar fixed to the viewport bottom; page gets matching bottom padding | Static HTML is cheap and exactly styleable | Segments: ● Mode · Dataset · Cal: OK/2/3/Invalid · Points: N · Last click: px → data · W × H |

### 2.3 Design elements that cannot be reproduced exactly, and the realistic equivalent
| Design | Limitation | Equivalent adopted |
|---|---|---|
| Live cursor coordinates while hovering | Click-only component; hover would need a custom JS component | "Last click" readout. Optional upgrade path: a `components.v2` custom component (§5.2, option E) |
| Native OS-style menu bar | No menu primitive | Popover menus with identical actions |
| Fixed-viewport, non-scrolling window | Streamlit pages scroll | Canvas bitmap sized to fit a 1000 × 640 box, so the workspace fits a 1440 × 900 screen; status bar fixed with CSS |
| Monospace numbers inside the data grid | Grid is canvas-rendered | Monospace used everywhere else; grid uses a fixed number format |
| × per row in the table | `data_editor` uses row selection + delete key/trash icon | `num_rows="delete"` (same function, native affordance) |

### 2.4 Design tokens → implementation
- `config.toml [theme]`: `primaryColor="#2B5797"`, `backgroundColor="#FFFFFF"`, `secondaryBackgroundColor="#F5F5F6"`, `textColor="#1C1E21"`, `font="IBM Plex Sans:<GF URL>"`, `codeFont="JetBrains Mono:<GF URL>"`, `baseFontSize=13`, `baseRadius` small. The keys exist in 1.68; values are fine-tuned in M4.
- `theme.py` holds every token from the Design System artboard as named constants (Blue 700/500/100, neutrals, Calibration #D97706, Success #27AE60, Error #C0392B, the 6-colour dataset palette, spacing constants). One CSS string is built from these constants, so no hex code is duplicated.
- Dataset identity table (stored on creation):

| Index | Colour | Marker |
|---|---|---|
| 0 | #3574C4 | circle (open, 1 px dot) |
| 1 | #C0392B | square |
| 2 | #27AE60 | diamond |
| 3 | #8E44AD | triangle up |
| 4 | #E67E22 | triangle down |
| 5 | #16A085 | cross |

  New datasets take the first colour not in use by a live dataset, so deleting and re-adding doesn't give two identical colours. Beyond 6, the shape cycle is offset so that (colour, shape) pairs stay unique up to 36 datasets.

---

## 3. Repository Structure

### 3.1 Layout
```
plotpoint/                         ← GitHub repo root (deployed to Community Cloud)
├── app.py                         ← ENTRY POINT. Page config, state bootstrap, layout composition,
│                                    event wiring. Reads top-to-bottom like the UI. ≈250 lines, heavily commented.
├── plotpoint/                     ← application package
│   ├── __init__.py                ← version string
│   ├── calibration.py             ← PURE maths: AxisScale, Calibration, solve, pixel↔data, validation
│   ├── model.py                   ← PURE data model: Point, Dataset, Document + mutation functions
│   ├── history.py                 ← PURE undo/redo snapshot stack
│   ├── export.py                  ← PURE CSV builder + number formatter
│   ├── imaging.py                 ← Pillow: decode, frames, EXIF orientation, mode normalisation,
│   │                                viewport crop/resize, marker overlay rendering
│   ├── canvas.py                  ← viewport maths (display↔original px), click/drag event handling + dedup
│   ├── state.py                   ← the ONLY place that touches st.session_state keys (bootstrap, accessors)
│   ├── panels.py                  ← Streamlit UI builders: menubar, toolbar, explorer, inspector, table, statusbar
│   └── theme.py                   ← design tokens + CSS
├── tests/
│   ├── conftest.py                ← fixtures; synthetic graph generator
│   ├── test_calibration.py
│   ├── test_model.py
│   ├── test_history.py
│   ├── test_export.py             ← includes golden-file test
│   ├── test_imaging.py
│   ├── test_canvas.py
│   ├── test_app.py                ← streamlit.testing.v1.AppTest integration tests
│   ├── e2e/test_browser.py        ← Playwright: real clicks on the deployed/local app
│   └── fixtures/                  ← generated images (PNG/JPG/GIF/TIFF variants) + expected_assignment_example.csv
├── .streamlit/config.toml         ← theme, toolbarMode, maxUploadSize
├── requirements.txt               ← runtime pins only (Cloud reads this)
├── requirements-dev.txt           ← pytest, hypothesis, playwright (not installed on Cloud)
├── README.md                      ← run, test, deploy, LEARN file list
└── .gitignore
```

### 3.2 Why this structure
- **The pure modules (`calibration`, `model`, `history`, `export`) import neither Streamlit nor Pillow.** They are fully unit-testable in milliseconds, and the maths a marker inspects is not tangled with UI code.
- **`state.py` is the single gateway to `st.session_state`**, which enforces one source of truth (§6). It stops panel code inventing ad-hoc keys.
- **`app.py` stays thin and readable**, so the professor can follow the whole application flow in one file. Each section is commented with the design region it implements and the requirement IDs from §1.
- No `pages/` folder, database, network calls or secrets are used. Deployment needs only `requirements.txt`; Pillow's wheels bundle libjpeg, libtiff and zlib, so no `packages.txt` is needed.

### 3.3 LEARN submission
`app.py` alone does not reproduce the app; the `plotpoint/` package is required. The README will contain a table listing **every** runtime source file, its purpose and line count, plus `requirements.txt` and `.streamlit/config.toml`. Recommended submission: `app.py` uploaded individually (the inspection requirement), plus a zip of the full repo and the deployed URL. **[decision §13-Q6]** If the course insists on one `.py`, a single-file build is possible (concatenate modules into `app.py` with a script), at the cost of a ~1,500-line file.

### 3.4 Pinned runtime dependencies
`streamlit==1.68.0`, `streamlit-image-coordinates==0.4.1`, `Pillow` (pinned at the version tested in M1; currently 13.0.0), `numpy`, `pandas` (both pinned in M1). Python 3.12 is selected in Community Cloud's Advanced settings.

---

## 4. Calibration Mathematics

### 4.1 Coordinate conventions
- **Image pixel space** `p = (c, r)`: `c` increases rightwards, `r` **downwards**, continuous, origin at the top-left corner of the *oriented* original image (after EXIF transpose, §7). Pixel `(i, j)` covers `[i, i+1) × [j, j+1)`, so its centre is at `(i+0.5, j+0.5)`.
- **Data space** `(x, y)`: graph values, `y` increasing **upwards** on a normal plot.
- **Linearised space** `q = (u, v) = (Tₓ(x), T_y(y))`, with `T(s) = s` for linear axes and `T(s) = log₁₀ s` for log axes. Inverses: `T⁻¹(w) = w` or `10^w`.

**Why linearise first:** on a log axis, equal pixel distances correspond to equal ratios. In linearised space both axes are linear, so the pixel↔data relation becomes affine and a single linear-algebra solve handles linear, log-log and both semi-log cases. The log base is irrelevant: `log_b` is a constant multiple of `log₁₀`, which the affine scale absorbs, so a graph labelled in ln or log₂ calibrates identically.

### 4.2 Model: two-dimensional basis (affine) transform
The user clicks three references: **O** (origin), **X** (a point on the x-axis) and **Y** (a point on the y-axis), and enters their values. In the axis-aligned case those values are `O:(x₀, y₀)`, `X:(x₁, y₀)`, `Y:(x₀, y₁)`.

The basis vectors, in pixels per linearised unit, are:

```
e_u = (p_X − p_O) / (u₁ − u₀)
e_v = (p_Y − p_O) / (v₁ − v₀)
B   = [ e_u  e_v ]          (2×2, columns are basis vectors)
```

**Data → pixel** (needed by the editable table and for drawing):
```
p = p_O + B · (q − q₀)
```

**Pixel → data** (needed for every click):
```
q = q₀ + B⁻¹ · (p − p_O),   then   x = Tₓ⁻¹(u),  y = T_y⁻¹(v)
```

Properties:
- **Y-down vs Y-up needs no special handling.** For an upright plot `e_v` has a negative row component, because moving up in data moves up the screen, i.e. towards smaller `r`. The sign is learned from the clicks, so reversed axes (e.g. depth plots) also work automatically.
- **Rotation, unequal scales and shear** are all captured, because `e_u` and `e_v` are arbitrary independent 2-D vectors.

### 4.3 General form (supports the design's six value fields)
The Calibration artboard has X **and** Y inputs for every reference. Equivalently, solve for the 6-parameter affine map `q = A p + t` from three correspondences `(pᵢ, qᵢ)`:

```
[ c₀ r₀ 1 ]         [ u₀ v₀ ]
[ c₁ r₁ 1 ] · C  =  [ u₁ v₁ ]     →   C = M⁻¹ Q   (3×2),   A = C[0:2]ᵀ,  t = C[2]
[ c₂ r₂ 1 ]         [ u₂ v₂ ]
     M                  Q
inverse:  p = A⁻¹ (q − t)       (computed with a linear solve, not an explicit inverse)
```

When `X` shares `y₀` and `Y` shares `x₀`, this is **identical** to §4.2 (`A = B⁻¹`, `t = q₀ − B⁻¹ p_O`). I implement the general form because:
- it gives the design's six fields real meaning;
- it lets a user calibrate from any three labelled grid intersections when the axes' intersection isn't at a labelled value (common on cropped plots).

The UI pre-fills P2-Y = P1-Y and P3-X = P1-X, so the normal workflow is the simple origin/X-ref/Y-ref procedure from your brief.

Numerical check already performed (§0.2): on a 7°-rotated semi-log synthetic plot, recovered values were exact to 10⁻¹⁵ and pixel round-trips to 10⁻¹³ px. `cond(A)` was 2.

### 4.4 Validation (blocking errors vs warnings)
Computed on every calibration commit; the result is a `CalibrationStatus` with a list of human-readable messages.

| Check | Rule | Severity | Message (example) |
|---|---|---|---|
| Completeness | 3 placed points, 6 parsed values | Blocking (state "In progress") | "Place P3 on the Y-axis" |
| Numeric | Each value parses as a finite float | Blocking | "P2 X: 'abc' is not a number" |
| Log domain | On a log axis, every value used for that axis > 0 | Blocking | "Y axis is logarithmic: P1 Y must be > 0 (got 0)" |
| Distinct pixels | Pairwise reference distance ≥ 10 original px | Blocking | "P2 is too close to P1" |
| Pixel non-collinearity | `|sin∠(p_X − p_O, p_Y − p_O)| ≥ sin 10°` | Blocking | "References are nearly in a line; place P3 on the other axis" |
| Data non-degeneracy | `|det[[u₁−u₀, v₁−v₀],[u₂−u₀, v₂−v₀]]| > 1e-12·scale`; in the axis-aligned case this means `x₁ ≠ x₀` and `y₁ ≠ y₀` | Blocking | "P2 X equals P1 X; the X reference needs a different value" |
| Conditioning | `cond(A) < 1e8` | Blocking above, warning above 1e5 | "Calibration is numerically unstable" |
| Perpendicularity | Pixel directions of the X and Y data axes differ from 90° by > 5° | **Warning** (genuinely skewed scans exist) | "Axes appear 8° from perpendicular. Check P2/P3 placement" |
| Handedness | Sign of `det A` implies one axis is reversed | **Warning** | "X increases leftwards. Is P2 on the correct side?" |

Invalid calibration: Digitize is disabled. Existing points keep their pixels, and their data cells show "—" until calibration is valid again. Nothing is lost.

### 4.5 Precision analysis
- **Click quantisation:** one CSS pixel equals `δ = crop_width / displayed_width` original pixels, ≈ 1.2 px for a 1200 px image shown at 1000 px. Zoom ×4 reduces this to ≈ 0.3 px.
- **Linear axis error:** `Δx ≈ δ / |e_u|`. Example: 50 nm per 97 px → 0.6 nm per click at 100 %.
- **Log axis error is relative:** `Δy / y ≈ ln(10) · δ / |e_v|`. Example: one decade over 120 px → ≈ 2 % at 100 % zoom, ≈ 0.5 % at ×4.
- **Reference placement errors dominate**, because they bias *every* point. The guidance shown in the UI is to pick references far apart and zoom in when placing them.
- **Storage:** float64 everywhere. Values the user types in the table are stored exactly as typed (§6.5), so "400" never displays as "399.9999999".
- **Display:** 6 significant figures by default (View → Display precision). Export precision is specified in §8.

### 4.6 Limitations of the chosen model (documented in Help)
- **No perspective correction.** A photo of a page taken at an angle makes parallel grid lines converge, which an affine map cannot represent. Error grows with distance from the references. Correcting it needs ≥ 4 references and a homography; out of scope by your instruction. It can be added later in the same pipeline (3×3 matrix instead of 2×3).
- No correction for lens barrel distortion, page curl or non-uniform scanner stretch.
- Supported scales are linear and logarithmic only. Reciprocal, probability, dB-as-linear-of-log and broken axes are not supported; polar plots are not supported.
- With exactly three references there is **no redundancy**, so a misplaced reference cannot be detected mathematically. Only the perpendicularity and handedness warnings catch it.

---

## 5. Canvas Implementation Recommendation

### 5.1 Requirements recap
Display the original image; capture clicks; return original-pixel coordinates; draw calibration and dataset markers; survive reruns; support undo, dataset switching, zoom and pan; never duplicate a point.

### 5.2 Options evaluated
| Option | How it would work | Verdict | Reason |
|---|---|---|---|
| **A. `streamlit-image-coordinates` 0.4.1** | Displays a bitmap in an iframe; returns `{x, y, width, height, unix_time}` per click, or drag start/end with `click_and_drag=True`; `on_click` callback | **Selected** | Source verified. It provides the *displayed* size with each event, so display→original mapping is exact regardless of CSS scaling or DPR. The timestamp enables dedup. Drag mode enables pan. Tiny, pure-Python wrapper over 60 lines of JS; works with 1.68 |
| B. Plotly `st.plotly_chart(on_select="rerun")` | Image as layout image; selection events | Rejected | Selection events fire for **trace points or box/lasso regions, not clicks on empty background**. Clicking anywhere on an image needs a hidden dense scatter grid, which limits precision to the grid spacing and is heavy. Native zoom is attractive but doesn't fix the core click problem |
| C. `streamlit-drawable-canvas` | Fabric.js canvas with background image | Rejected | Unmaintained since 2023; its background-image path depends on a Streamlit internal removed in later releases (known breakage) |
| D. `st.image` + manual coordinate inputs | Type pixel coordinates | Rejected | Fails Ease of use |
| E. Custom `st.components.v2` component | Own HTML/JS: client-side markers, hover readout, wheel zoom | **Fallback / upgrade path** | Most capable (live cursor, smooth zoom), but ~200 lines of JS to write, test and maintain. Used only if the M1 spike disqualifies A, or after mandatory scope is complete |

Decision rationale: you asked for the simplest reliable solution. Option A meets every mandatory need. Its known gaps (hover readout, smooth zoom) affect only a status-bar nicety and the bonus zoom, which §5.4 handles with server-side viewports.

### 5.3 Rendering pipeline (every rerun)
1. `base = imaging.get_frame(asset_sha, frame)` → normalised RGB array, **cached** with `st.cache_data`, keyed on `(sha, frame)`.
2. `view = canvas.viewport(W, H, zoom, centre)` → crop rectangle `(x₀, y₀, c_w, c_h)` in original px (floats, clamped to the image).
3. Crop and resize to the render size `(r_w, r_h)` that fits a 1000 × 640 box, preserving aspect ratio. Resampling: LANCZOS when shrinking, NEAREST at zoom ≥ 4 so true pixels are visible for precise placement. **Cached** on `(sha, frame, view, size)`.
4. Draw overlays on a copy at render resolution, so markers keep a constant on-screen size: dataset markers (only visible datasets), calibration triangles with dashed crosshairs and P-labels, selection halo. Each marker has a 1 px white under-stroke for contrast on dark plots.
5. Encode as PNG (compression level 3). Pass to the component with `width="content"`: natural size, but never wider than the column.

### 5.4 Coordinate mapping (one function pair in `canvas.py`, unit-tested)
The click payload gives `(cx, cy)` in CSS px and `(d_w, d_h)`, the displayed image size in CSS px.

```
display → original:   X = x₀ + (cx + 0.5) · c_w / d_w        Y = y₀ + (cy + 0.5) · c_h / d_h
original → render:    rx = (X − x₀) · r_w / c_w              ry = (Y − y₀) · r_h / c_h
```

- **Image scaling and canvas dimensions:** handled by using `d_w, d_h` from the event itself, never an assumed width.
- **Aspect ratio:** preserved at render time. `c_h/d_h` and `c_w/d_w` are computed separately, so even a CSS distortion would map correctly.
- **Image offset:** `offsetX/Y` are relative to the `<img>` element, so margins or centring inside the iframe don't matter.
- **Pan offset and zoom:** captured entirely by `(x₀, y₀, c_w, c_h)`.
- **Device pixel ratio:** `offsetX` and `img.width` are both CSS pixels, so the DPR cancels. HiDPI only affects sharpness (optional 2× render, evaluated in the M1 spike).
- **Zoom:** levels {1, 1.5, 2, 3, 4, 6, 8} relative to fit; zooming keeps the viewport centre; Fit resets it.
- **Pan tool:** the component runs in `click_and_drag` mode. A drag from `(x₁, y₁)` to `(x₂, y₂)` moves the centre by `(x₁ − x₂)·c_w/d_w`, clamped to the image.

### 5.5 Duplicate-point prevention (rerun safety)
Three independent layers:
1. **Callback-only mutation.** Clicks are processed in the component's `on_click` callback (`canvas.handle_canvas_event`). Streamlit runs widget callbacks exactly once per value change, *before* the script body. **The script body never mutates the model**; it only renders.
2. **Timestamp guard.** `ui.last_event_ts` stores the `unix_time` of the last processed event; an event with the same timestamp is ignored. This covers any re-delivery of a stale value, e.g. after the component re-mounts.
3. **Pure, testable handler.** `handle_canvas_event(doc, ui, payload) → (doc', ui', effect)` is a pure function, unit-tested with repeated identical payloads (T-CNV-1).

### 5.6 Spike (first task of M1, go/no-go)
Before building on option A, a 1-hour throw-away spike will confirm in a real browser (local + Community Cloud, Playwright at DPR 1 and 2):
- (a) the mapping accuracy is within ±1 original px at several window widths;
- (b) changing the image bitmap each rerun doesn't remount the component or flicker unacceptably;
- (c) switching `click_and_drag` doesn't lose the component;
- (d) the payload size and latency for a 1000 × 640 PNG are acceptable on Cloud.

If (b) or (d) fails, switch to option E.

---

## 6. State-Management Architecture

### 6.1 Principle: unidirectional data flow
```
user event ──► widget callback ──► pure mutation on Document/UIState (+ history push)
                                                     │
script body (top→bottom) ◄───────────────────────────┘   renders everything from state; no mutation
```
- **Single source of truth:** three objects in `st.session_state`, accessed only via `state.py`:

| Key | Type | Undoable? | Contents |
|---|---|---|---|
| `pp_doc` | `Document` | **Yes** (snapshotted) | axes, calibration, datasets, points, ID counters |
| `pp_history` | `History` | — | undo and redo stacks of `Document` snapshots |
| `pp_ui` | `UIState` | No | active tool, active dataset ID, selected point ID, zoom, centre, last event timestamp, editor key version, display precision, show-calibration flag |
| `pp_image` | `ImageAsset` or None | No | raw bytes, SHA-256, filename, format, byte size, frame count, current frame, oriented W×H, original mode |

- **Derived values are never stored:** the transform matrix, calibration status, point counts and data coordinates (where derivable) are computed from the document on demand, with `functools.lru_cache` on the calibration solve keyed by an immutable calibration tuple.
- **Widget ↔ model sync rule:** every widget has a namespaced key (`w_…`).
  - Its `on_change` callback writes into the model.
  - When the model changes programmatically (undo, dataset switch), `state.py` overwrites `st.session_state[w_key]` **before** the widget is instantiated in that run. This is the only time Streamlit permits it.
  - Hence undo correctly reverts a dataset-name text box, for example.

### 6.2 Tool / mode state machine
```
            upload image
 [NO_IMAGE] ───────────► [CALIBRATE] ──(calibration valid)──► [DIGITIZE]
                              ▲   ▲                                │ ▲
                Recalibrate ──┘   └──── calibration invalid ◄──────┘ │
                                         (scale change, undo)        │
                         [SELECT] ◄──── toolbar/menu ──────► [PAN] ──┘
```
- Digitize is enabled only when the calibration is valid.
- Select and Pan are always available once an image is loaded.
- The click handler dispatches on `ui.tool`.

### 6.3 Image lifecycle
- New upload → decode and validate (§7). If the current document has points, show a confirmation `st.dialog`: "Replace current project? Export first." Cancel keeps the existing project and ignores the new file.
- New project resets the document, history and UI, and creates "Dataset 1" (matching the Calibration artboard, where a default dataset already exists).
- Raw bytes live in `pp_image`. Decoded frames come from `st.cache_data`, so a rerun never re-decodes.

### 6.4 Undo / redo
- **Snapshot (memento) pattern:** before each undoable mutation, push a deep copy of the `Document` onto the undo stack and clear redo. Undo pops it into the current document and pushes the current document onto redo.
- **Why snapshots instead of command objects:** a document is tiny (hundreds of points ≈ tens of KB). Snapshots are trivially correct for compound edits (a table commit touching ten cells is *one* undo step) and can't drift out of sync. Inverse-command bugs are the classic undo failure. Cap: 200 snapshots.
- **Undoable:** add, move or delete a point; table commit; add, rename, recolour or delete a dataset; place a calibration point; change calibration values; change axis scale; clear a dataset.
- **Not undoable** (UI state): tool, zoom/pan, active dataset, selection, axis-label typing. Label edits are committed on blur/Enter and are non-destructive.
- After undo/redo, `state.repair_ui()` makes UI references valid again. For example, if the active dataset no longer exists, the first dataset becomes active.

### 6.5 Editable table (bonus B2) commit protocol
1. Build the active dataset's `DataFrame` from the model. Columns: `#`, `Sel`, `<x_label>`, `<y_label>`, `px X`, `px Y`. Row order = point order, and the position → `point_id` list is recorded at build time.
2. Render `st.data_editor(key=f"w_table_{ds_id}_{ui.editor_version}", num_rows="delete", on_change=commit_table)`. Only the X and Y columns are editable.
3. `commit_table` reads `st.session_state[key]` → `{edited_rows, deleted_rows, added_rows}` and maps positions to point IDs. For each edit it:
   - validates the value (finite; > 0 on a log axis; the resulting pixel within the image bounds ± 25 %);
   - computes the new pixel position with the **inverse transform** (§4.3);
   - stores the **typed values exactly** together with the new pixel.

   It then applies all edits and deletions as **one undoable transaction**, rejects the whole commit with a toast naming the cell if any value is invalid, and increments `ui.editor_version`.
4. The key rotation in step 3 discards the editor's internal delta state. The next run shows a fresh grid built from the model, so edits are never applied twice, and rejected edits visibly revert. The canvas re-renders in the same run, so **the marker moves immediately**.

---

## 7. Image Handling Specification
Pipeline in `imaging.decode(bytes)`:
1. **Size guards:** `server.maxUploadSize = 25` MB; `Image.MAX_IMAGE_PIXELS = 50_000_000`; catch `DecompressionBombError` and show a friendly message.
2. **Content sniffing:** `Image.open` decides the format from the bytes, and only PNG, JPEG, GIF and TIFF are accepted. A `.png`-renamed BMP is rejected with a clear message. Corrupt files (`UnidentifiedImageError`, `OSError` during `load()`) are rejected without crashing.
3. **Frames/pages:** `n_frames = getattr(img, "n_frames", 1)`.
   - If > 1, the explorer shows "Frame/Page k of n" (`st.number_input`), defaulting to frame 1, with a caption: "Animated GIF: frame 1 of 12 shown" / "Multi-page TIFF: page 1 of 3".
   - Each frame is obtained with `seek(k)`, then `.copy()` as RGBA. Pillow composites GIF deltas and disposal correctly, so later frames are complete images, not partial deltas.
   - Changing frame keeps the document if the dimensions are the same (calibration still valid); otherwise it requires the replace-project confirmation.
   - **Never silently corrupt:** frames are never merged or averaged.
4. **Orientation:** `ImageOps.exif_transpose()` on JPEG/TIFF, so the pixel space equals what the user sees. The project info shows "rotated per EXIF" when applied.
5. **Mode normalisation → RGB for display** (the original mode is kept in metadata; coordinates never depend on mode):

| Mode | Handling |
|---|---|
| RGB | as is |
| L (grayscale) | → RGB (visually identical) |
| 1 (bilevel) | → L → RGB |
| P / PA (palette GIF/PNG) | → RGBA, then alpha composite on white |
| LA / RGBA | alpha composite on **white**, because transparent plot exports would otherwise render black |
| CMYK (TIFF/JPEG) | → RGB via Pillow |
| I;16 / I;16B / I / F (16-bit/float TIFF, scientific scanners) | NumPy: scale by the actual min–max range to 0–255 (display only) → L → RGB. Never naive `convert`, which clips (verified, §0.2) |

6. Metadata for the explorer: filename, W × H, format, size in KB/MB, mode, frame count.

---

## 8. CSV Export Specification
Implemented by `export.build_csv(doc, *, precision=None) -> str`, a pure function with no Streamlit dependency.

### 8.1 Structure (per your brief; byte-level example confirmation **[PDF-pending]**)
Let the exported datasets be `D₁…D_N` in **explorer order** (creation order; Q4 decides whether empty datasets are included).
- **Row 1:** for each `Dᵢ`: `[Dᵢ.name, ""]`. The name sits in the first cell of its pair; the second cell is blank.
- **Row 2:** for each `Dᵢ`: `[x_label, y_label]`.
- **Rows 3…(2 + max_len):** row `k` holds, for each `Dᵢ`: `[xₖ, yₖ]` if `Dᵢ` has ≥ k points, else `["", ""]`.
- **Every row has exactly 2N cells.** No index column, point IDs, dataset IDs, pixel coordinates, units row, comments or trailing metadata.

Example (N = 2; A has 3 points, B has 2):
```
Sample A,,Sample B,
Wavelength (nm),Absorbance (AU),Wavelength (nm),Absorbance (AU)
325.0,0.233,350.0,0.154
350.0,0.4,400.0,0.36
375.0,0.6,,
```

### 8.2 Encoding rules
- Python `csv.writer` with `QUOTE_MINIMAL`. Names or labels containing `,`, `"` or newlines are quoted and escaped per RFC 4180 (`"Sample ""A"", run 2"`).
- Line terminator `\r\n` (RFC 4180; opens cleanly in Excel, LibreOffice and pandas). UTF-8 **without** BOM, so the file stays byte-clean for automated checking. The Excel µ/° display issue is noted in Help.
- **Numbers:** default = shortest round-trip representation (`repr(float)`, e.g. `325.0`, `0.000417`, `1.5e-07`). This loses no precision and never invents digits. Option: N significant figures, chosen in the export popover. **[PDF-pending: if the example shows fixed decimals such as `325.000`, the default changes to match.]**
- Points within a dataset: insertion order **[decision Q2]**.
- Values must be finite, which calibration validation guarantees. `build_csv` asserts it, so a NaN can never silently reach the file.
- File name: `<image-stem>_plotpoint.csv`. MIME type `text/csv`.

### 8.3 Export preconditions (UI)
Export is enabled when: the image is loaded, the calibration is valid, ≥ 1 dataset has ≥ 1 point, and both axis labels are non-empty (pre-filled "X"/"Y"). The disabled button's tooltip states which condition is missing.

---

## 9. Testing Strategy

Tooling: `pytest`; `hypothesis` for property-based maths tests; `streamlit.testing.v1.AppTest` for headless UI flows; Playwright with the pre-installed Chromium for real-browser E2E. Custom components can't be clicked in AppTest, so canvas logic is tested as pure functions and through E2E. Coverage target: ≥ 95 % lines for the pure modules.

| Area | Test IDs | What is asserted |
|---|---|---|
| **Image upload** | T-IMG-1…6 | PNG, JPEG, GIF, TIFF (uncompressed, LZW, Deflate) decode to the expected W×H; wrong-extension and corrupt files raise a typed `ImageError` with a message; oversize/bomb rejected; extension in caps (`.TIF`) accepted |
| **Colour/grayscale modes** | T-IMG-7…12 | Each mode in §7 → RGB of the correct size; RGBA transparent background → white; I;16 gradient keeps > 250 distinct levels; CMYK converts; palette GIF with transparency |
| **Frames & orientation** | T-IMG-13…16 | 3-frame GIF: each frame selectable and distinct; 2-page TIFF of different sizes; EXIF orientation 6 → W/H swapped and the known pixel lands where expected |
| **Calibration: linear** | T-CAL-1, 2 | Exact recovery on axis-aligned synthetic graphs; non-zero origin (e.g. x₀ = 300) |
| **Logarithmic** | T-CAL-3…5 | Log-log and data spanning 10⁻⁶–10⁶; ln-labelled graph gives the same result |
| **Semi-log** | T-CAL-6…8 | Log-x/lin-y and lin-x/log-y |
| **Rotated** | T-CAL-9…11 | Rotations ±1°, ±7°, ±15° with shear and anisotropic scale; error < 1e-9 |
| **Validation** | T-CAL-12…16 | Each blocking rule in §4.4 triggers with the right message; warnings for skew and reversed axes; reversed-axis graph still computes correctly; recalibration recomputes points |
| **Property tests** | T-CAL-P1, P2 | Hypothesis over random non-degenerate affines and scales: `data_to_pixel(pixel_to_data(p)) ≈ p` and the converse |
| **Pixel mapping (canvas)** | T-CNV-1…9 | Duplicate payload (same `unix_time`) adds exactly one point; display↔original at zoom 1/2/8 with pan, odd display widths and `d_w` ≠ `r_w`; drag-pan clamping; Select hit-testing picks the nearest marker within tolerance and nothing outside it |
| **Inverse mapping** | T-CNV-10 | Marker drawn for an edited value lands within 0.5 render px of the analytic position |
| **Dataset management** | T-MDL-1…8 | Add/rename/delete/select; IDs never reused; unique-name enforcement (case-insensitive, trimmed); deleting a middle dataset keeps the others' colours and shapes; first-free-colour reuse; switching datasets never alters another dataset's points |
| **Undo/redo** | T-HIS-1…8 | Undo each undoable action type; redo; redo cleared by a new action; 200-cap; undo dataset deletion restores points *and* ID; undo calibration placement; compound table commit = one step; UI repaired after undo |
| **CSV structure** | T-CSV-1…12 | **Golden byte test against the assignment example**; header layout (blank second cell); unequal lengths padded; N = 1 and N = 6; quoting of `,` `"` and newline; Unicode labels; precision round-trip (`float(cell) == value`); sig-fig option; dataset ordering; no extra columns; `\r\n` endings; empty-dataset policy; non-finite assertion |
| **Session state** | T-UI-1…4 (AppTest) | Fresh session initialises defaults; tool transitions follow the §6.2 machine; widget-sync after undo restores the text-box value; replace-project dialog keeps the old project on Cancel |
| **Editable table** | T-TBL-1…8 | Edit X → pixel moves via inverse; exact typed value stored; invalid text rejected with revert; ≤ 0 on a log axis rejected; out-of-image rejected; row delete; multi-cell commit is one undo step; **re-running the script after a commit applies nothing again** (key rotation) |
| **Streamlit reruns** | T-RR-1…3 | 20 consecutive AppTest reruns with no interaction leave the document byte-identical; reruns after each action type don't duplicate effects; cached decode isn't re-invoked (call counter) |
| **UI/appearance** | T-UI-5…8 | Status bar text for each mode; visibility toggle hides markers only; every menu item triggers its handler; disabled states match the design (Upload: everything but Open disabled) |
| **E2E (browser)** | E2E-1…7 | Upload → calibrate → digitize 2 datasets → export, then parse the downloaded CSV and compare against known synthetic truth (±1 px tolerance); DPR 1 and 2; window widths 1280/1440/1920; zoom ×4 + pan then click accuracy; table edit moves the marker; Ctrl+Z works and is not hijacked inside text inputs |
| **Deployment** | D1…D6 | §10 checklist run against the live URL |
| **Repo** | T-REPO-1, 2 | No `pages/` directory; `app.py` runs with only `requirements.txt` installed in a clean venv |

Synthetic fixtures are generated by `conftest.py`: graphs drawn with known ticks and known point positions, then rotated, converted to each mode and saved in each format. Every test therefore has ground truth; no hand-measured screenshots are used.

---

## 10. Deployment Plan (Streamlit Community Cloud)
1. **Repository:** public GitHub repo `plotpoint` with the layout in §3. Default branch `main`. **[decision Q7: your GitHub account; I can push once you connect a repo]**
2. **Files Cloud reads:** `app.py` (main file path), `requirements.txt` (exact pins), `.streamlit/config.toml` (theme, `server.maxUploadSize=25`, `client.toolbarMode="minimal"`). No secrets are needed.
3. **Python version:** choose 3.12 in Advanced settings at deploy time. It can't be changed later without redeploying.
4. **Deploy early (M1).** A skeleton deploy de-risks the platform before features exist; each milestone merge redeploys automatically.
5. **Verification checklist on the live URL:**
   - D1: cold start < 60 s;
   - D2: upload each format;
   - D3: full E2E-1 flow;
   - D4: CSV opens in Excel/LibreOffice;
   - D5: fonts load;
   - D6: two browser tabs have independent sessions.
6. **Operational notes:** Cloud apps sleep after a period without traffic, so open the URL before demos and grading. Session state is per tab and lost on refresh; the Help text tells users to export before closing.
7. **Submission:** live URL + `app.py` (and the package zip, per Q6) uploaded to LEARN; README "Reproduce locally" commands.

---

## 11. Technical Risks & Mitigations

| # | Risk | Likelihood / Impact | Mitigation |
|---|---|---|---|
| K1 | Rerun re-delivers the last click, creating duplicate points | High / High | Callback-only mutation + `unix_time` guard + pure handler tests (§5.5) |
| K2 | Component remounts or flickers when the bitmap changes; slow base64 payloads on Cloud | Medium / Medium | Bitmap capped to 1000 × 640, PNG level 3, cached renders; M1 spike go/no-go; fallback option E |
| K3 | Third-party component breaks on future Streamlit | Low (pinned) / High | Exact version pins; fallback E documented; tiny surface area |
| K4 | `data_editor` delta re-application ("ghost edits") | High if naive / High | Versioned editor key rotated after every commit (§6.5); T-TBL-8 |
| K5 | CSV doesn't match the assignment example byte-for-byte | Medium (PDF missing) / High (15 pts) | Obtain PDF; golden-file test; formatting isolated in one function |
| K6 | User enters log exponents (2, 3) instead of values (100, 1000) | Medium / Medium | Field hint "enter axis values as printed, e.g. 10, 100"; non-blocking warning when a log axis's reference values are small consecutive integers (e.g. 2 and 3), which usually means exponents were typed |
| K7 | Photos with perspective produce systematic error | Medium / Medium | Documented limitation; skew warning; Help advises flat scans |
| K8 | Memory pressure on Cloud from large images | Low / High | 25 MB / 50 MP limits; cached arrays; display-size renders only |
| K9 | Shortcut conflicts (`C`/`R` reserved; Ctrl vs Cmd on macOS; Ctrl+Z inside text inputs) | Medium / Low | Calibrate = `K`, Select = `V`, Digitize = `D`, Pan = `H`, zoom `I`/`O`/`F`; verify Cmd mapping and input-focus behaviour in E2E-7; buttons always clickable |
| K10 | Misplaced reference undetectable with 3 points | Medium / High | Perpendicularity/handedness warnings; P-labels and crosshairs on canvas; one-click undo |
| K11 | Red/green dataset confusion for colour-blind users | Certain for some users / Medium | Unique marker shapes; colour picker to override |
| K12 | Google Fonts blocked or slow | Low / Low | Fallback stack `system-ui, sans-serif` / `monospace` |
| K13 | Session lost on browser refresh | Medium / Medium | Help warning; export always one click away. (Project save/load JSON is a possible future addition, out of scope) |
| K14 | Displayed float noise after edits | Medium / Low | Store typed values exactly; display with significant figures |

---

## 12. Ordered Implementation Milestones
Each milestone ends with: tests green, a short demo note, deploy updated, and **your approval** before the next starts.

| # | Milestone | Scope | Exit criteria |
|---|---|---|---|
| **M0** | Inputs & decisions | Receive the assignment PDF; answer §13 | CSV example captured as a fixture; decisions recorded in README |
| **M1** | Scaffold + canvas spike + first deploy | Repo, pins, config, theme skeleton; spike §5.6; hello-world on Community Cloud | Spike criteria (a)–(d) pass (or switch to E); live URL works |
| **M2** | Pure core | `calibration.py`, `model.py`, `history.py`, `export.py` + full unit and property tests | T-CAL, T-MDL, T-HIS, T-CSV all green; golden CSV passes |
| **M3** | Image pipeline | `imaging.py`: decode, frames, orientation, normalisation, overlay rendering | T-IMG green on all fixtures |
| **M4** | UI shell | Menu bar, toolbar, three-panel layout, status bar, Upload empty state, design tokens | Visual check against artboards 1–3 at 1440 px; T-UI-5…8 |
| **M5** | Calibration workflow | Calibrate tool, P1–P3 placement, value inputs, validation messages, progress, auto-switch, Recalibrate | Synthetic graphs calibrate within 1 px in the browser; all validation messages reachable |
| **M6** | Digitization, datasets, undo | Digitize/Select tools, markers, dataset CRUD + visibility, read-only table, delete point, undo/redo + shortcuts | **All mandatory requirements R1–R13 demonstrable**; T-CNV, T-RR, T-UI green |
| **M7** | Export | Download button, preconditions, precision option | E2E-1 CSV matches ground truth; opens in Excel |
| **M8** | Bonus features | B1 zoom + pan; B2 editable table with inverse mapping | T-TBL, E2E-5/6 green |
| **M9** | Hardening & submission | Full E2E matrix, performance pass, accessibility labels, README, LEARN bundle, final deploy | D1–D6 pass on live URL; submission package ready |

---

## 13. Open Decisions (my recommended default in bold)

| # | Question | Default if you don't specify |
|---|---|---|
| Q1 | Upload the NE111 assignment PDF? | Required before M2's golden test is frozen |
| Q2 | Point order within a dataset in CSV | **Click order** (alternative: sorted by X, as the handoff proposed) |
| Q3 | Number format in CSV | **Shortest exact representation**; option for N significant figures |
| Q4 | Datasets with zero points at export | **Omitted, with an on-screen note** (alternative: include header columns only) |
| Q5 | Meaning of the explorer checkbox | **Canvas visibility only** (export unaffected) |
| Q6 | LEARN submission | **`app.py` + zip of the repo + live URL** (alternative: single-file `app.py` build) |
| Q7 | GitHub account/repo for deployment | You provide or connect a repo when we reach M1 |
