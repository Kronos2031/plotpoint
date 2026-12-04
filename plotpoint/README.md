# PlotPoint — Scientific Plot Digitizer

NE111 Engineering Project, University of Waterloo.

PlotPoint is a single-page Python/Streamlit app that pulls numerical data out of an image of a graph:

1. You upload a scan or screenshot of a plot.
2. You calibrate its axes with three reference points. Axes can be linear or log, and the graph can be slightly rotated.
3. You click the data points. Each point goes into one of several named, coloured datasets.
4. You check and edit the values in a live table. Editing a value moves its marker on the image.
5. You export everything as a CSV in the layout the assignment requires.

**Version 1.0.0.** Milestones M1–M5 are complete and tested locally. Live deployment on Streamlit Community Cloud is done by the owner (see "Deploy" below); it has **not** been tested by the developer. See `PROJECT_RECORD.md` for decisions, test results and risks.

## Features

| Area | What you can do |
|---|---|
| Upload | PNG, JPG/JPEG, GIF, TIFF (colour or greyscale, 8/16-bit, multi-page and animated with a frame selector, EXIF rotation applied). Drag-and-drop, the folder button or **File → Open image…**. Max 25 MB / 50 megapixels; bad files get a clear message |
| Calibrate (`K`) | Click P1 (origin), P2 (a tick on the X axis) and P3 (a tick on the Y axis), then type their values in the inspector. Linear or Log₁₀ per axis. Handles rotated scans (affine transform). Clear validation messages for close-together, collinear or negative-on-log references. **Re-place** moves one reference; **Recalibrate** redoes all of them, keeping the typed values |
| Digitize (`D`) | Each click adds a point to the active dataset in click order. Points stay at their pixel position, so they follow the calibration if it changes |
| Datasets | Add, select, rename, recolour, show/hide markers, delete (with confirmation), clear. Each new dataset gets a new colour and marker shape |
| Select (`V`) | Click a marker to select it. Its values appear in the inspector; **Delete** removes it |
| Table | Point number, X, Y, pixel X, pixel Y for the active dataset. Editing X or Y moves the marker (inverse transform). Rows can be deleted. Invalid values (text, non-positive on a log axis) are rejected and reverted |
| Zoom and pan | `I` / `O` zoom, `F` fit, `H` pan tool (drag). Clicks stay accurate at every zoom level |
| Undo/redo | `Ctrl+Z` / `Ctrl+Shift+Z` for every change to points, datasets, labels and calibration |
| Export | **Export CSV**: row 1 dataset names, row 2 X/Y labels, then values in click order at full precision. Empty datasets are left out, and you're told which |
| Status bar | Tool, active dataset, calibration state, point count, the last click (pixels → data) and image size and zoom |

### Keyboard shortcuts

| Key | Action | Key | Action |
|---|---|---|---|
| `V` | Select tool | `I` | Zoom in |
| `K` | Calibrate tool | `O` | Zoom out |
| `D` | Digitize tool | `F` | Fit to window |
| `H` | Pan tool | `Delete` | Delete the selected point |
| `Ctrl+Z` | Undo | `Ctrl+Shift+Z` | Redo |

Shortcuts are ignored while you are typing in a text field (browser-tested). On macOS, Streamlit's shortcut handling is expected to accept `Cmd` for `Ctrl`; this was not tested on a Mac, so use the toolbar undo/redo buttons if it doesn't work.

## How to use

1. **Open** a graph image: drop it on the start screen, or use the folder button.
2. **Calibrate.** The Calibrate tool is active after loading.
   - Click the axis origin (P1), a labelled tick on the X axis (P2) and a labelled tick on the Y axis (P3).
   - In the right-hand **Calibration Points** panel, type each point's value. P2's Y and P3's X default to P1's.
   - Choose Linear or Log for each axis first. On log axes, type the printed values (10, 100), not exponents.
   - Once all three points are valid, the tool switches to Digitize by itself.
3. **Name the axes** in the **Axes** section, e.g. `Wavelength (nm)` and `Absorbance (AU)`.
4. **Digitize.** Click each data point.
   - Use **+ Add dataset** in the left panel for each extra curve.
   - Rename or recolour a dataset in the **Active Dataset** section.
5. **Check** the values in the bottom table. Edit a cell to correct a point.
6. **Export CSV** (top-right button, or **File → Export CSV**).

**Help → Getting started** in the app repeats these steps.

## Files

| Path | Purpose |
|---|---|
| `app.py` | Streamlit entry point. **This is the main file for Community Cloud and the `.py` file submitted on LEARN** |
| `plotpoint/state.py` | Session state (document, undo history, UI state, image), commits, cached image work |
| `plotpoint/actions.py` | Every widget callback: tools, canvas clicks, uploads, calibration, datasets, table edits, export |
| `plotpoint/panels.py` | The UI: menu bar, toolbar, explorer, canvas, data table, inspector, status bar, dialogs |
| `plotpoint/calibration.py` | Calibration maths: 3-point affine transform, linear/log axes, validation, pixel ↔ data |
| `plotpoint/model.py` | Data model: datasets, points, calibration references |
| `plotpoint/history.py` | Undo/redo snapshots |
| `plotpoint/export.py` | CSV export in the assignment's two-header-row format |
| `plotpoint/imaging.py` | Image decoding (formats, modes, frames, EXIF) and canvas rendering |
| `plotpoint/canvas.py` | Display ↔ original-pixel geometry, zoom/pan, click parsing |
| `plotpoint/theme.py` | Design-system tokens and CSS (IBM Plex Sans / JetBrains Mono) |
| `.streamlit/config.toml` | Theme, 25 MB upload limit |
| `requirements.txt` | Runtime dependencies (read by Community Cloud) |
| `requirements-dev.txt` | Test dependencies |
| `tests/` | Unit and app tests (pytest), browser tests (`tests/e2e/`), fixtures |
| `prototype/canvas_prototype.py` | M1 canvas prototype, kept for the canvas accuracy browser test |
| `docs/screenshots/` | Screenshots of the finished app |
| `docs/TA_TESTING_CHECKLIST.md` | Step-by-step manual test for a marker |
| `docs/PlotPoint_Architecture_Plan.md` | Approved architecture |
| `PROJECT_RECORD.md` | Decisions, dependencies, test results, risks, milestones |
| `OVERNIGHT_PROGRESS.md` | Log of the M4 completion and M5 QA run |

## Run locally

Python 3.12 or 3.13.

```bash
python -m venv .venv
```
```bash
source .venv/bin/activate
```
On Windows, use `.venv\Scripts\activate` instead.
```bash
pip install -r requirements-dev.txt
```
```bash
streamlit run app.py
```

The app opens at <http://localhost:8501>. A sample graph is in `tests/fixtures/demo_spectrum.png`.

## Tests

Unit, model, export and full-app (Streamlit AppTest) tests: 287 tests, about 1 minute.
```bash
pytest tests
```

The browser tests need Node.js and Playwright (`npm install playwright`, then `npx playwright install chromium`).

**Full app (52 checks).** First, generate the demo graph:
```bash
mkdir -p e2e_out && python tests/e2e/make_demo_graph.py e2e_out/demo_spectrum.png --json e2e_out/demo.json
```
Then start the app:
```bash
streamlit run app.py --server.port 8599 --server.headless true
```
In a second terminal, run the checks:
```bash
node tests/e2e/app_e2e.js http://localhost:8599 e2e_out
```

**Canvas click accuracy (17 checks).** Start the M1 prototype:
```bash
streamlit run prototype/canvas_prototype.py --server.port 8599 --server.headless true
```
Then, in a second terminal:
```bash
node tests/e2e/canvas_e2e.js http://localhost:8599
```

## Deploy to Streamlit Community Cloud

1. **Create the repository.** On your GitHub account, create a new **public** repository named `PlotPoint`.
2. **Upload the files.**
   - On the repository page, choose **Add file → Upload files**.
   - Drag in the *contents* of this folder, including the hidden `.streamlit` folder and `.gitignore`. Commit to `main`.
   - Some file pickers hide dot-folders. Afterwards, check that `.streamlit/config.toml` is in the repository. If it isn't, create it with **Add file → Create new file** and paste in its contents.
   - Do not upload a `.venv` folder.
3. **Create the app.** Go to <https://share.streamlit.io>, sign in with GitHub, and choose **Create app → Deploy a public app from GitHub**.
4. **Point it at the code.** Repository `<your-account>/PlotPoint`, branch `main`, main file path `app.py`.
5. **Set Python 3.12.** Open **Advanced settings** and choose **Python 3.12**. You can't change it later without deleting and redeploying the app.
6. **Deploy.** The first build takes a few minutes. Then run through `docs/TA_TESTING_CHECKLIST.md` on the live URL.

The app has no secrets and needs no environment variables.

## Submitting on LEARN

The assignment states:

> "You must upload our .py file to LEARN so the code can be inspected. When doing so you should put the link to your app in the comment box so the person marking it can visit your running app."

So:
1. In the LEARN dropbox, upload **`app.py`**.
2. Also upload the project ZIP, so the `plotpoint/` modules that `app.py` imports can be inspected.
3. Paste the live app URL (e.g. `https://<something>.streamlit.app`) into the **comment box**.
4. Open the URL in a private browser window first, to check that it loads without signing in.

## Known limitations

- **Affine calibration only.** It handles rotation, scaling and shear, but not perspective (a photo taken at an angle).
- **No live hover readout.** The status bar shows the coordinates of the *last click*, because the canvas component only reports clicks.
- **Fixed limits.** Uploads are limited to 25 MB and 50 megapixels. Very large scans may be slow on Community Cloud's free tier.
