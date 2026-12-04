# PlotPoint — Project Record

Running log of decisions, dependencies, tests and risks. Updated at the end of every milestone.

**Current status (2026-12-04): v1.0.0. M4 (workstation UI) and M5 (QA and deployment preparation) complete and tested locally. All 287 pytest tests, 53/53 app browser checks and 17/17 canvas browser checks pass. Live Streamlit Community Cloud deployment is the owner's step and has NOT been tested yet (R5).** M1 approved; M2 and M3 approved 2026-12-04.

> The NE111 assignment PDF and its example CSV were received and read on 2026-12-04. The example is stored verbatim as `tests/fixtures/assignment_example.csv`; PlotPoint's export matches it exactly (§3).

---

## 1. Decision log

| # | Date | Decision | Source / reason |
|---|---|---|---|
| D1 | 2026-12-04 | CSV keeps **click order**; points are never sorted by X | Owner decision |
| D2 | 2026-12-04 | CSV uses **full round-trip float precision** (`repr(float)`); never rounded to 3 decimals. Whole numbers drop `.0` (D23) | Owner decision; the assignment prescribes no fixed rounding |
| D3 | 2026-12-04 | Datasets with **zero points are excluded** from the CSV, and the UI says so | Owner decision |
| D4 | 2026-12-04 | Visibility toggle hides **markers only**; hidden datasets are still exported | Owner decision |
| D5 | 2026-12-04 | Submission = `app.py` separately + ZIP of all supporting source files | Owner decision |
| D6 | 2026-12-04 | Dedicated `PlotPoint` GitHub repo on the owner's personal account; owner uploads the folder | Owner decision |
| D7 | 2026-12-04 | CSV row 1 = dataset name in the first cell of each pair, second cell blank | Owner spec (overrides the design handoff) |
| D8 | 2026-12-04 | 3-point affine calibration solved in linearised (log10) space | Approved architecture |
| D9 | 2026-12-04 | Canvas component: **streamlit-image-coordinates 0.4.1**, confirmed by the M1 browser prototype (§3) | M1 result |
| D10 | 2026-12-04 | Canvas bitmap = fixed 1120×700 grey backdrop with the image centred, displayed with `width="stretch"`. The component's `"content"` mode overflows and scrolls instead of shrinking (seen in its CSS), so it is not used | M1 finding |
| D11 | 2026-12-04 | Clicks processed **only in the component's `on_click` callback**, with a `unix_time` guard; the script body never adds points | M1: the naive pattern duplicated points (2 → 5 after 3 reruns) |
| D12 | 2026-12-04 | No half-pixel correction on click coordinates. Measured signed errors have mixed sign, with no systematic bias | M1 measurement |
| D13 | 2026-12-04 | Zoom and pan are server-side: viewport crop + drag-to-pan using the component's `click_and_drag` mode | M1: pan moved the view by −100.58 px vs −100.58 px expected |
| D14 | 2026-12-04 | Calibration validity uses geometric checks (separation, angle, data non-degeneracy) instead of the matrix condition number | `cond(A)` depends on units (nm vs amps) and would falsely reject valid graphs |
| D15 | 2026-12-04 | Keyboard shortcuts avoid `C` and `R`, which Streamlit reserves: Calibrate = `K` | Streamlit 1.68 docs |
| D17 | 2026-12-04 | Handout CSV verification is **fixture-driven**: the example is copied verbatim into `tests/fixtures/assignment_example.csv`; the test rebuilds those datasets in PlotPoint, exports them and compares structure and exact text | The PDF can't be read by the test suite; a verbatim fixture makes the comparison exact and repeatable |
| D18 | 2026-12-04 | Datasets left out of the CSV (no points) are reported by `export.excluded_datasets()` so the UI can tell the user | Owner decision D3 |
| D19 | 2026-12-04 | "Grayscale" is decided from the **pixels** (R = G = B), not the colour mode | GIFs are always palette mode, and grayscale scans are often saved as RGB; a mode-based check mislabelled both (caught by a failing test) |
| D20 | 2026-12-04 | Canvas bitmap sent as PNG when ≤ 600 KB, otherwise JPEG (`imaging.display_format`) | Mitigates R3 (2.7 MB/click worst case for photographic scans) |
| D21 | 2026-12-04 | 16/32-bit and float images are stretched over their real value range for display; NaNs shown as black | Naive conversion clips them to white. Display only; coordinates are unaffected |
| D22 | 2026-12-04 | MPO (multi-picture JPEG from cameras/phones) is treated as a single-frame JPEG | Extra MPO frames are previews or stereo views, not pages |
| D23 | 2026-12-04 | Whole-number coordinates are written **without a trailing `.0`** (`2`, not `2.0`); every other value stays the shortest round-trip text. Still lossless: `float(text)` returns exactly the stored value | The handout example writes `0,2,3,1,5,2`. Refines D2's formatting without any rounding |
| D24 | 2026-12-04 | Axis labels are **shared**: one X and one Y label per image, repeated over every dataset pair in row 2 | Owner-verified handout; closes R11 |
| D25 | 2026-12-04 | Negative CSV checks compare a candidate CSV **against the handout fixture** (not against a rebuild of itself) | A self-consistent wrong file (e.g. swapped labels or sorted rows) round-trips through a rebuild, so only a comparison with the reference can catch it |
| D26 | 2026-12-04 | Confirmation dialogs (replace image, new project, delete dataset, open image) act **inline** and close with `st.rerun()` | `st.dialog` stays open after a button callback; only a rerun from inside the dialog closes it (found in browser testing) |
| D27 | 2026-12-04 | Menus are **keyed `st.popover`s** with `on_change="rerun"`; every menu item runs through `actions.run_menu`, which also closes the menus | Popovers otherwise stay open after an item is chosen |
| D28 | 2026-12-04 | Zoom shortcuts are `I` / `O` / `F` (not `+`, `-`, `0`) | Streamlit 1.68 rejects symbol keys in `shortcut=` |
| D29 | 2026-12-04 | Calibrate → Digitize auto-switch is applied after **every** document change that makes calibration valid, including undo/redo | Undo of a broken reference left the user in Calibrate (bug found by the browser suite) |
| D30 | 2026-12-04 | The status bar shows the **last click** (pixels → data), not hover coordinates | The canvas component reports clicks only; a hover readout would need a custom component |
| D31 | 2026-12-04 | Table columns: `#` 40 px, X/Y 280 px, pixel X/Y 90 px; X/Y display precision selectable (View menu, 4–10 significant figures); the CSV is always full precision | The table overflowed horizontally at 1280 px with wider columns |
| D32 | 2026-12-04 | New datasets take the first free `Dataset n` name; dataset IDs are never reused | Avoids duplicate names after deletion; IDs keep undo snapshots unambiguous |
| D33 | 2026-12-04 | The M1 prototype now runs standalone (`streamlit run prototype/canvas_prototype.py`) and keeps its own browser test | `app.py` now runs the full app; the canvas accuracy suite must stay runnable (no coverage removed) |
| D34 | 2026-12-04 | Version 1.0.0 (`plotpoint/__init__.py`, shown in the menu bar) | Release for submission |
| D16 | 2026-12-04 | The UI layer will separate `actions.py` (callbacks that change state) from `panels.py` (widgets) | Keeps the "callbacks mutate, body renders" rule auditable |

## 2. Dependencies

| Package | Version | Why | Where |
|---|---|---|---|
| streamlit | 1.68.0 | Framework; needs `shortcut=`, keyed horizontal containers, `data_editor` callbacks | runtime |
| streamlit-image-coordinates | 0.4.1 | Click/drag coordinates on an image (verified in M1) | runtime |
| pillow | 13.0.0 | Decode PNG/JPEG/GIF/TIFF, EXIF orientation, rendering | runtime |
| numpy | 2.5.5 | Calibration linear algebra, 16-bit image normalisation | runtime |
| pandas | 3.1.2 | Data table (`st.data_editor`) | runtime |
| pytest | 9.2.0 | Unit tests | dev |
| hypothesis | 6.170.28 | Property-based round-trip tests | dev |
| Playwright (Node) + Chromium | 1.63.0 | Browser verification (`tests/e2e/canvas_e2e.js`) | dev only |

Python 3.12 is recommended on Community Cloud. Development ran on 3.13; the packaged ZIP was also installed and tested in a clean Python 3.12 environment (§3).

## 3. Test record

### Final M4/M5 run (2026-12-04, v1.0.0)
| Check | Command | Result |
|---|---|---|
| Full pytest suite | `pytest tests` | **287 passed, 0 skipped, 0 failed** |
| Lint | `pyflakes app.py plotpoint prototype tests/*.py tests/e2e/*.py` | clean |
| App browser suite (Chromium, 1440×1024) | `node tests/e2e/app_e2e.js` | **53/53 passed** |
| Canvas accuracy browser suite (M1 prototype) | `node tests/e2e/canvas_e2e.js` | **17/17 passed** |
| Packaged ZIP, extracted elsewhere, fresh Python 3.12.3 venv | pytest + both browser suites against the extracted copy | **287 passed; 53/53; 17/17** (see below) |

| File | Tests | Contents |
|---|---|---|
| `test_app.py` | 32 | Streamlit AppTest of the real `app.py`: upload, calibration via the inspector, auto-switch, digitizing, datasets, visibility, select/delete, undo/redo, menus, dialogs, table edits, export text |
| `test_app_qa.py` | 36 | M5 QA. **All 4 axis combinations × rotations 0°, 6°, −9°** through the UI widgets: values within 1e-9 relative, inverse transform within 1e-6 px. Collinear and negative-log rejection. 9 format/mode uploads (PNG/JPG/GIF/TIFF colour and grey, 16-bit), EXIF-rotated JPEG, 3-page TIFF frame selector, 4 bad uploads (truncated, text, BMP, 8000×7000). Upload-limit config. Dataset identity/colour/isolation through rename/delete/undo. Tool/dataset switching keeps points; no duplicates across reruns. Multi-cell table edit as one undo step with exact marker moves; log-axis negative edit rejected. An app session reproducing **the handout CSV exactly** |
| earlier files | 219 | Unchanged from M2/M3 (below) |

App browser suite (`tests/e2e/app_e2e.js`) covers:
- **Upload.** Start screen; metadata.
- **Calibration.** P1–P3 placed within 0.28 px of the true pixel; banner text; auto-switch; shortcut letters typed into a text field are ignored.
- **Digitizing.** Two datasets (15 points), values within 0.43 of the one-CSS-pixel tolerance.
- **CSV.** Third (empty) dataset excluded and reported; CSV name, row 1, row 2, values, padding and full precision.
- **Undo/redo.** `Ctrl+Z` / `Ctrl+Shift+Z`.
- **Visibility.** Hiding a dataset leaves it in the export.
- **Select tool.** Select, delete and undo.
- **Zoom and pan.** Zoom 150%; click accuracy at 200% zoom (0.11 px); pan error 0 px; Fit.
- **Table.** Rejection of an out-of-image edit, an accepted edit that moves the point, and edit undo.
- **Validation.** Invalid reference value; log-zero rejection.
- **Dialogs and menus.** Delete dialog, dataset deletion and undo; File / Help / View menus; New project.
- **Console.** No console errors.

Screenshots: `docs/screenshots/01–08` (08 = 1280×800 laptop).

### Package verification (2026-12-04)
The steps:
1. Zipped the project folder.
2. Extracted it into an empty directory.
3. Created a new Python **3.12.3** virtual environment and installed `requirements-dev.txt` (exact pins).
4. Ran `pytest tests`: **287 passed**.
5. Started `app.py` from the extracted copy: `app_e2e.js` **53/53**.
6. Started `prototype/canvas_prototype.py` from the extracted copy: `canvas_e2e.js` **17/17**.

The server logs showed no errors or tracebacks. Python 3.12 is the version recommended for Community Cloud.

### Bugs found and fixed in M4/M5
| Bug | Found by | Fix |
|---|---|---|
| Undo did not return the tool to Digitize when it made the calibration valid again | Browser suite | D29 |
| Dialogs stayed open after their buttons; menus stayed open after an item | Browser suite | D26, D27 |
| Material icons rendered as text | Screenshot review | A global font rule no longer overrides the icon font |
| Large vertical gaps between layout blocks | Screenshot review | Corrected the block-gap CSS selector |
| Data table overflowed horizontally at 1280 px | Laptop screenshot | D31 |
| Symbol keys rejected as shortcuts at start-up | App start-up error | D28 |

Two test expectations were corrected, each with a technical reason:
- New dataset names now follow D32.
- A float comparison that differed by 2e-16 now uses `approx(abs=1e-12)`; the exact-text comparison with the handout fixture is unchanged.

No test was deleted, skipped or weakened.


### Final M2/M3 run (2026-12-04, after the handout fixture was added)
| Check | Command | Result |
|---|---|---|
| Full unit suite | `pytest tests` | **219 passed, 0 skipped, 0 failed** |
| Handout comparison | `pytest tests/test_assignment_csv.py -v` | **22 passed** |
| Lint | `pyflakes app.py plotpoint prototype tests/*.py` | clean |
| Browser regression | `node tests/e2e/canvas_e2e.js` | **17/17 passed**, accuracy identical to M1 |

First run with the fixture: the structure tests passed but the exact-text test **failed**. PlotPoint wrote `0.0,2.0,3.0,…` where the handout has `0,2,3,…`. Fixed by D23; all three handout tests now pass.

| File | Tests | Contents |
|---|---|---|
| `test_calibration.py` | 44 | **4-configuration matrix** (lin/lin, lin/log, log/lin, log/log) × rotations 0°, 3°, −8°, 15°, forward and inverse |
| `test_rotated_images.py` | 32 | Real raster graphs for all 4 configurations, rotated 0°, 4°, −7°, 12°, saved as PNG and JPEG and decoded through the real pipeline; data recovered within 0.5 % of axis span (**measured worst case 0.134 %, ≈1 px**); inverse puts each marker back on its dot |
| `test_assignment_csv.py` | 22 | Handout: header layout (name, blank ×3), structure and values, **exact text**, exporter-vs-handout comparator. **14 wrong layouts rejected** against the fixture: name repeated in the blank cell, x/y suffixes in the name row, blank cells missing, label row swapped, per-dataset labels, header rows swapped, label row missing, extra index column, fixed decimals (`0.000`), rows sorted by X (click order lost), changed value, dropped point, X/Y swapped, semicolon delimiter. Plus 4 self-tests of the comparison machinery |
| `test_imaging_canvas.py` | 84 | 16-bit PNG, 32-bit TIFF, 16-bit big-endian TIFF, float TIFF with NaN, constant 16-bit image, grayscale/CMYK JPEG, palette PNG, bilevel Group-4 TIFF, JPEG-in-TIFF, RGBA TIFF, grayscale GIF, MPO camera JPEG, GIF partial-frame compositing, **all 8 EXIF orientations**, content-based grayscale, `describe()`, PNG/JPEG display format |
| `test_model_history_export.py` | 37 | Expectations updated for D23 (`325`, not `325.0`); +8 cases showing the number format is lossless (`0.1+0.2` → `0.30000000000000004`, `1e16` → `1e+16`, `-0.0` → `0`) |

### M1-era unit tests (for history): `pytest tests` → 109 passed
| File | Covers |
|---|---|
| `tests/test_calibration.py` | Linear/linear, linear/log, log/linear, log/log; rotations ±1°, ±7°, ±15°; shear; reversed axes; inverse (data→pixel) round-trips; every validation rule; 200 random property-based round-trips |
| `tests/test_model_history_export.py` | Dataset IDs/colours/markers/names; points; recalibration; inverse edits; undo/redo; CSV layout, quoting, Unicode, precision, empty-dataset exclusion |
| `tests/test_imaging_canvas.py` | PNG, JPEG, GIF, TIFF (raw/LZW/Deflate); modes L/1/P/RGB/RGBA/LA/CMYK/I;16/F; transparency → white; animated GIF frames; multi-page TIFF; EXIF orientation; corrupt/unsupported/truncated/oversized files; display↔original mapping at zoom 1–8 and 4 display widths; duplicate-payload guard; pan delta |

### M1 browser verification: `node tests/e2e/canvas_e2e.js` → **17/17 passed**
Real Chromium against Streamlit 1.68.0. Error = distance between the known target and the recorded point, in original-image pixels. Tolerance = one CSS pixel at that display size, the best a mouse click can do.

| Check | Displayed width | Max error | Tolerance |
|---|---|---|---|
| 1440×900, DPR 1 | 1310 px | 0.55 px | 1.01 px |
| 1440×900, **DPR 2** (high-DPI) | 1310 px | 0.55 px | 1.01 px |
| 1100×800 | 970 px | 0.71 px | 1.36 px |
| 1920×1080 | 1790 px | 0.34 px | 0.74 px |
| Column narrowed to 60 % live (no reload) | 780 px | 1.24 px | 1.69 px |
| Window resized to 1000 px after load | 516 px | 1.84 px | 2.55 px |
| Zoom ×3 | 1310 px | 0.17 px | 0.34 px |
| Zoom ×8 | 1310 px | 0.06 px | 0.13 px |
| After drag-pan at zoom ×2 | 1310 px | 0.25 px | 0.50 px |

| Behaviour check | Result |
|---|---|
| 5 reruns + tool switches + zoom/fit after a click (safe pattern) | 1 point before, 1 after ✔ |
| Clicking the same spot again is still recorded | ✔ |
| Control experiment: naive pattern | 2 → 5 points after 3 reruns (the bug the guard prevents) ✔ |
| Drag-pan distance | expected (−100.58, −50.29), got (−100.58, −50.28) ✔ |
| Pan adds no points | ✔ |
| Browser console errors | none ✔ |

Performance (local): click → marker visible, median **101 ms**. Bitmap per click: **25 KB** for a line plot; **2.7 MB** worst case (photo-like noise), see risk R3.

### M2/M3 regression and performance
- Browser suite re-run after the M2/M3 changes: **17/17 passed**, accuracy numbers identical to M1.
- Largest allowed upload (49 MP, 70 MB PNG): decode 1.25 s; first canvas render + format choice 0.59 s. Peak process memory 682 MB, including the test's own image generation (see R10).

### Not yet tested (needs the owner)
- **Live deployment on Streamlit Community Cloud** (needs the owner's GitHub repo; steps in README). After deploying, run `docs/TA_TESTING_CHECKLIST.md` on the live URL.
- Keyboard shortcuts on macOS (`Cmd` vs `Ctrl`) and in Safari/Firefox. All browser tests ran in Chromium on Linux.

### Assignment PDF traceability (read 2026-12-04)
| PDF requirement | Where it is handled | Status |
|---|---|---|
| Upload png, jpg, gif, tiff, colour and greyscale | `imaging.py` (M3) | **Done**: start screen, toolbar, File → Open; tested in AppTest and the browser |
| Calibrate: origin, a point on the x-axis, a point on the y-axis | `calibration.solve`: P1 = origin, P2 on x-axis (blank Y inherits P1), P3 on y-axis (blank X inherits P1) | **Done**: Calibrate tool + inspector; tested |
| Name the x and y values | `Document.x_label / y_label`, shared over datasets (D24) | **Done**: inspector Axes section; tested |
| Multiple named datasets from one image | `model.py` | **Done**: explorer + inspector; tested |
| Linear, log and semi-log axes | `calibration.py`, all 4 configs | Done + tested |
| Somewhat rotated scans | Affine transform; rotated raster tests | Done + tested |
| Points overlaid as clicked, one colour per dataset, new colour per new dataset | `model.PALETTE`, `imaging.draw_overlay` | **Done**: tested in the browser |
| Undo points, delete datasets | `history.py`, `model.delete_dataset` | **Done**: Edit menu, toolbar, `Ctrl+Z`, delete dialog; tested |
| CSV: row 1 names, row 2 x/y names, then x, y values | `export.py` | **Matches the handout exactly** |
| Bonus: zoom | `canvas.py` zoom/pan | **Done**: toolbar, View menu, `I`/`O`/`F`, pan; browser-tested |
| Bonus: live CSV table that moves the marks when edited | `model.set_point_data` (inverse transform) | **Done**: data table; edits move markers; browser- and AppTest-tested |
| Streamlit Community Cloud, single page (no multipage) | One `app.py`, no `pages/` folder | Ready; **deploy by owner** |
| Submit the `.py` on LEARN with the app link in the comment box | D5 | Owner, at the end |

## 4. Outstanding risks

| # | Risk | Status / mitigation |
|---|---|---|
| R1 | Exact CSV format vs the handout example | **Closed 2026-12-04.** Exact-text match with the handout fixture (D23); 14 wrong layouts rejected |
| R2 | Requirements in the PDF that are not in the brief | **Closed 2026-12-04.** PDF read; every requirement is mapped in the traceability table (§3). None is missing from the plan |
| R3 | Large bitmap payload for photographic scans (2.7 MB/click worst case) on Cloud | **Mitigated** (`display_format`, D20) and wired into the canvas in M4. Latency on Cloud to be seen after deployment |
| R4 | Canvas taller than a small laptop screen | **Closed.** Canvas 1008×630 at 1440 px; whole workstation fits at 1280×800 (screenshot 08) |
| R5 | App not yet verified on Community Cloud | **Open.** Owner deploys (README) and runs `docs/TA_TESTING_CHECKLIST.md` on the live URL |
| R6 | Third-party component maintenance | Low. Versions pinned; fallback = custom `st.components.v2` component (documented in the architecture plan) |
| R7 | `data_editor` re-applying edits | **Closed.** Editor key rotates after every commit; one undo step per edit; browser- and AppTest-tested |
| R8 | Shortcut behaviour inside text inputs and Cmd vs Ctrl on macOS | **Partly closed.** Typing in text fields does not trigger shortcuts (browser check). macOS Cmd not tested; toolbar buttons are the fallback |
| R9 | Perspective distortion in photographed graphs | Documented limitation of the affine model |
| R10 | Memory on Community Cloud for uploads near the 50 MP limit | **Watch.** Measured 682 MB peak locally (upper bound). If Cloud restarts the app on large scans, lower `MAX_PIXELS` to 25 MP (one constant in `imaging.py`) |
| R11 | Handout may use different axis labels per dataset | **Closed 2026-12-04.** The handout uses shared labels (D24) |
| R12 | Non-integer values: the handout shows only whole numbers, so its exact style for decimals is unknown | **Low.** Decimals use the shortest lossless text (`0.233`, not `0.233000`), consistent with D2 and the owner's precision rule |

## 5. Milestone log
| Milestone | Status | Summary |
|---|---|---|
| M1 | **Approved 2026-12-04** | Canvas prototype verified in the browser (17/17) |
| M2 | **Approved 2026-12-04** | CSV exporter matches the handout example exactly; 14 wrong layouts rejected; 4-configuration calibration matrix; rotated-raster end-to-end tests |
| M3 | **Approved 2026-12-04** | Image pipeline: all formats/modes, frames, EXIF, content-based grayscale, display-format choice, large-image measurements |
| M4 | **Complete 2026-12-04; pending owner review** | Full workstation: menu bar, toolbar, explorer, canvas, data table, inspector, status bar, dialogs, help, shortcuts |
| M5 | **Complete 2026-12-04 (local)** | QA against the rubric (`test_app_qa.py`, browser suite), docs, TA checklist, packaged ZIP verified in a clean Python 3.12 environment. Live deployment: owner |

## 6. Work done ahead of schedule (for review, from M1)
Before M1 was formally authorised, the pure, Streamlit-free core modules were written and unit-tested: `calibration.py`, `model.py`, `history.py`, `export.py`. M1 needs `canvas.py` and `imaging.py`. These four are kept because they are fully tested and independent of the UI. Untested UI-layer drafts were removed from this folder and will not be used until M1 is approved.

## 7. Known limitations (v1.0.0)
- **Affine calibration only.** No perspective correction for photos taken at an angle (R9).
- **No hover coordinates.** The status bar shows the last click (D30).
- **Canvas grid labels** are part of the uploaded image, so they are not in the app's monospace font.
- **The `Delete` key** removes a point only when one is selected. Otherwise, use **Edit → Remove last point**.
- **Large uploads.** Uploads near the 50 MP limit may be slow or memory-heavy on Community Cloud (R10).
- **Browser coverage.** Browser-tested in Chromium only; Safari, Firefox and macOS shortcuts are untested.
