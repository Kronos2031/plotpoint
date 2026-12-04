# PlotPoint — TA Testing Checklist

This is a manual test of the live app, organised by the marking rubric. It takes about 10 minutes.

**Test image:** `tests/fixtures/demo_spectrum.png` (in the ZIP), or any graph image.

**Demo graph's true axes:**
- X: 300 at the left axis end, 650 at the right end.
- Y: 0 at the bottom, 2.0 at the top.
- The orange tick marks in the corners show where to click.

Tick each box as it passes.

## 1. Image upload (10)
- [ ] The start screen shows a drop area and a **Getting started** panel.
- [ ] Drag `demo_spectrum.png` onto the drop area, or click **Browse files**. The graph appears in the centre and a toast reports `1200 × 800, PNG, colour`.
- [ ] The left **Project** panel shows the file name, size and format.
- [ ] **File → Open image…** opens a dialog for a second upload. Choosing a different image while points exist asks before replacing the project.
- [ ] Try a `.jpg`, a `.gif` and a `.tif`. All load. A greyscale image is reported as `grayscale`.
- [ ] A non-image (e.g. a `.txt` renamed to `.png`) shows a clear error, and the app keeps working.

## 2. Calibration (part of 15)
After loading, the **Calibrate** tool is active (amber) and the right panel says **Calibration**.

**Place the references:**
- [ ] Click the bottom-left axis corner. **P1** appears with an orange triangle and the X/Y inputs unlock.
- [ ] Type `300` and `0`.
- [ ] Click the bottom-right axis end (**P2**) and type X = `650`. Its Y shows `= P1 Y`.
- [ ] Click the top of the Y axis (**P3**) and type Y = `2.0`.

**Check the result:**
- [ ] The panel shows **✓ Calibration valid**. The tool switches to **Digitize** by itself, and the status bar shows `Cal: OK`.
- [ ] Click anywhere on the plot. The status bar shows `Click: px → data` with sensible values (e.g. the 450 nm gridline reads ≈ 450).

**Error handling:**
- [ ] **Re-place** under P2, then click right next to P1. A warning says the points are too close or collinear.
- [ ] Undo with `Ctrl+Z`.
- [ ] Set **Y scale → Log**. A clear error appears, because Y = 0 cannot be on a log axis.
- [ ] Set **Y scale** back to Linear.

## 3. Axis labels and CSV (15)
- [ ] In **Axes**, set the X label to `Wavelength (nm)` and the Y label to `Absorbance (AU)`. The table column headers change.
- [ ] Clearing a label and pressing Enter is refused with a message.
- [ ] After digitizing (section 4), click **Export CSV** (top right).
- [ ] Open the file:
  - Row 1 has each dataset name followed by a blank cell.
  - Row 2 has `Wavelength (nm),Absorbance (AU)` once per dataset.
  - The values follow in click order, one X/Y column pair per dataset.
- [ ] A dataset with no points is left out of the file, and a toast says so.

## 4. Datasets and editing (15)
**Digitize two datasets:**
- [ ] With **Digitize** (`D`), click 5 points on the solid curve. Each click adds a blue marker and a row in the bottom table.
- [ ] Rename the dataset to `Sample A` in **Active Dataset → Name**, then press **Rename** (or Enter).
- [ ] **+ Add dataset** (left panel). A new dataset gets a new colour and marker shape. Click 4 points on the dashed curve.
- [ ] Hide `Sample A` with its checkbox. Its markers disappear, but it is still exported.
- [ ] Change a dataset's colour. Its markers and tab change colour.

**Undo, redo and delete:**
- [ ] `Ctrl+Z` removes the last point. `Ctrl+Shift+Z` restores it.
- [ ] **Edit → Remove last point** and **Edit → Clear active dataset** both work and can be undone.
- [ ] **Select** tool (`V`): click a marker. The inspector shows **Selected Point**. **Delete point** removes it.
- [ ] **Delete** the active dataset (inspector). A confirmation dialog appears, and confirming removes it. `Ctrl+Z` brings it back.

## 5. Ease of use and appearance (25 + 20)
- [ ] The layout follows a scientific workstation:
  - menu bar and toolbar at the top;
  - explorer on the left;
  - canvas in the centre with the data table under it;
  - inspector on the right;
  - status bar at the bottom.
- [ ] Every menu item (File / Edit / View / Tools / Help) does something, and each menu closes after use.
- [ ] **Help → Getting started / Calibration / Keyboard shortcuts / About** all open.
- [ ] Toolbar buttons show tooltips with their shortcuts on hover.
- [ ] **File → New project** asks for confirmation and returns to the start screen.

## 6. Bonus
- [ ] **Zoom.** `I` zooms in, `O` zooms out and `F` fits; the toolbar shows the zoom %. Clicks stay accurate when zoomed. **Pan** (`H`) moves the view by dragging.
- [ ] **Editable table.** Calibration is valid, so the X and Y cells are editable. Change a point's X value and press Enter: its marker moves on the image to the new position. `Ctrl+Z` moves it back.
- [ ] Typing text, or a negative value on a log axis, is rejected and reverted.
- [ ] Deleting a row (select the row, then the bin icon) removes that point.
