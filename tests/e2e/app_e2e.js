// M4 browser verification of the complete PlotPoint workstation (Playwright + Chromium).
//
// Usage (from the repository root):
//   python tests/e2e/make_demo_graph.py OUT/demo_spectrum.png --json OUT/demo.json
//   streamlit run app.py --server.port 8599 --server.headless true
//   node tests/e2e/app_e2e.js http://localhost:8599 OUT
//
// The demo graph has exactly known axis geometry (see make_demo_graph.py), so every
// click can be checked: the status bar reports the clicked original pixel and its
// data coordinates, and the exported CSV is compared with the true values.
// Screenshots of each workflow stage are written to OUT.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URL = process.argv[2] || 'http://localhost:8599';
const OUT = process.argv[3] || '.';
const G = JSON.parse(fs.readFileSync(path.join(OUT, 'demo.json'), 'utf8'));
const [W, H] = G.size;
const BW = 1120, BH = 700, PAD = 10;
const results = [];
const consoleErrors = [];

function record(name, pass, detail = {}) {
  results.push({ name, pass, detail });
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}  ${JSON.stringify(detail)}`);
}

async function idle(page, extra = 250) {
  await page.waitForTimeout(150);
  await page.waitForFunction(() => {
    const app = document.querySelector('[data-testid="stApp"]');
    const state = app && app.getAttribute('data-test-script-state');
    return state !== 'running' && document.querySelectorAll('[data-stale="true"]').length === 0;
  }, null, { timeout: 30000 });
  await page.waitForTimeout(extra);
}

// ---- canvas geometry (mirrors plotpoint/canvas.py make_view + make_layout)
function layout(zoom = 1, centre = null) {
  const cw = W / zoom, ch = H / zoom;
  const [cx, cy] = centre || [W / 2, H / 2];
  const x0 = Math.min(Math.max(cx - cw / 2, 0), W - cw);
  const y0 = Math.min(Math.max(cy - ch / 2, 0), H - ch);
  const scale = Math.min((BW - 2 * PAD) / cw, (BH - 2 * PAD) / ch);
  const rw = Math.max(1, Math.round(cw * scale)), rh = Math.max(1, Math.round(ch * scale));
  return { x0, y0, cw, ch, rw, rh, ox: Math.floor((BW - rw) / 2), oy: Math.floor((BH - rh) / 2) };
}

async function imageBox(page) {
  await page.waitForFunction(() => {
    const f = document.querySelector('.st-key-workspace iframe');
    const im = f && f.contentDocument && f.contentDocument.getElementById('image');
    return im && im.complete && im.naturalWidth > 0 && im.getBoundingClientRect().width > 0;
  }, null, { timeout: 30000 });
  const frame = page.frameLocator('.st-key-workspace iframe');
  return await frame.locator('#image').boundingBox();
}

async function screenOf(page, X, Y, L) {
  let box = await imageBox(page);
  const toScreen = (b) => [b.x + (L.ox + (X - L.x0) * L.rw / L.cw) * b.width / BW,
                           b.y + (L.oy + (Y - L.y0) * L.rh / L.ch) * b.height / BH];
  let [sx, sy] = toScreen(box);
  const vh = page.viewportSize().height;
  if (sy < 70 || sy > vh - 40) {
    await page.evaluate((dy) => {
      const main = document.querySelector('[data-testid="stMain"]') || document.scrollingElement;
      main.scrollBy(0, dy); window.scrollBy(0, dy);
    }, sy - vh / 2);
    await page.waitForTimeout(300);
    box = await imageBox(page);
    [sx, sy] = toScreen(box);
  }
  return { sx, sy, box };
}

async function clickOriginal(page, X, Y, L = layout()) {
  const { sx, sy } = await screenOf(page, X, Y, L);
  await page.mouse.click(sx, sy);
  await idle(page);
}

async function status(page) { return (await page.locator('.pp-statusbar').innerText()).replace(/\s+/g, ' '); }

function lastClick(text) {
  const m = text.match(/Click: ([-\d.]+), ([-\d.]+) px(?: → ([-\d.e+]+), ([-\d.e+]+))?/);
  return m ? { px: +m[1], py: +m[2], x: m[3] !== undefined ? +m[3] : null, y: m[4] !== undefined ? +m[4] : null } : null;
}

async function typeInto(page, key, text) {
  const input = page.locator(`.st-key-${key} input`).first();
  await input.click();
  await input.fill(text);
  await input.press('Enter');
  await idle(page);
}

async function press(page, key) { await page.locator(`.st-key-${key} button`).first().click(); await idle(page); }

async function shortcut(page, keys) {
  await page.locator('.pp-statusbar').click({ position: { x: 600, y: 10 } }); // focus the page, not an input
  await page.keyboard.press(keys);
  await idle(page);
}

async function download(page, key = 'export_btn') {
  const [dl] = await Promise.all([page.waitForEvent('download'), page.locator(`.st-key-${key} button`).first().click()]);
  const file = path.join(OUT, `export_${Date.now()}.csv`);
  await dl.saveAs(file);
  await idle(page);
  return { name: dl.suggestedFilename(), text: fs.readFileSync(file, 'utf8') };
}

function parseCsv(text) { return text.replace(/\r\n$/, '').split('\r\n').map((r) => r.split(',')); }

async function datasetNames(page) {
  return await page.evaluate(() => [...document.querySelectorAll('[class*="st-key-dsbtn_"]')]
    .map((el) => el.querySelector('button p').textContent.trim()));
}

async function shot(page, name) { await page.waitForTimeout(400); await page.screenshot({ path: path.join(OUT, name) }); }

// Expected data tolerance: one CSS pixel of click error at the displayed scale, in data units.
function tolerance(box) {
  const L = layout();
  const origPerCss = (BW / box.width) / (L.rw / L.cw); // original pixels per CSS pixel
  return { x: 1.5 * origPerCss * 350 / 1000, y: 1.5 * origPerCss * 2.0 / 600, px: 1.5 * origPerCss };
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1024 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => consoleErrors.push(String(e)));

  // ------------------------------------------------------------ 1. Upload state
  await page.goto(URL);
  await page.waitForSelector('.pp-statusbar', { timeout: 60000 });
  await idle(page, 800);
  record('upload state: drop zone, getting started, status', (await page.locator('.pp-drop-title').count()) === 1
    && (await page.locator('.pp-getting-started').count()) === 1 && (await status(page)).includes('No image loaded'));
  record('upload state: tools disabled, export disabled',
    await page.locator('.st-key-tool_digitize button').first().isDisabled() && await page.locator('.st-key-export_btn button').first().isDisabled());
  await shot(page, '01_upload.png');

  // ------------------------------------------------------------ 2. Load image
  await page.setInputFiles('.st-key-emptystate input[type=file]', path.join(OUT, 'demo_spectrum.png'));
  await page.waitForSelector('.st-key-workspace iframe', { timeout: 30000 });
  await idle(page, 800);
  const meta = await page.locator('.st-key-explorer').innerText();
  record('image loaded: explorer shows file and metadata', meta.includes('demo_spectrum.png') && meta.includes('1200 × 800 · PNG'), { meta: meta.slice(0, 80) });
  let st = await status(page);
  record('status bar: Calibrate tool, Cal 0/3, image size', st.includes('Calibrate') && st.includes('Cal: 0/3') && st.includes('1200 × 800'), { st });
  const box = await imageBox(page);
  const tol = tolerance(box);
  record('canvas is the dominant region', box.width > 900, { width: box.width, height: box.height });

  // ------------------------------------------------------------ 3. Calibration
  const refs = [G.p1, G.p2, G.p3];
  for (let i = 0; i < 3; i++) {
    await clickOriginal(page, refs[i].px[0], refs[i].px[1]);
    const c = lastClick(await status(page));
    const err = c ? Math.hypot(c.px - refs[i].px[0], c.py - refs[i].px[1]) : 1e9;
    record(`calibration: P${i + 1} placed at the clicked pixel`, err <= tol.px, { got: c, want: refs[i].px, err: +err.toFixed(3) });
    if (refs[i].x) await typeInto(page, `ref_${i}_x`, refs[i].x);
    if (refs[i].y) await typeInto(page, `ref_${i}_y`, refs[i].y);
    if (i === 1) {
      const insp = await page.locator('.st-key-inspector').innerText();
      record('calibration banner asks for P3 after P2', insp.includes('Click to place P3') && insp.includes('2 of 3 points placed'));
      await shot(page, '02_calibration.png');
    }
  }
  st = await status(page);
  record('calibration complete: switched to Digitize, Cal OK', st.includes('Digitize') && st.includes('Cal: OK'), { st });
  record('explorer calibration summary says Calibrated', (await page.locator('.st-key-calsummary').innerText()).includes('Calibrated'));

  // ------------------------------------------------------------ 4. Axis labels and dataset names
  {
    // Shortcut letters typed key by key into a text field must not switch tools or zoom.
    const input = page.locator('.st-key-axis_x_label input').first();
    await input.click();
    await page.keyboard.type('hvkiof', { delay: 60 });
    await input.press('Enter');
    await idle(page);
    st = await status(page);
    record('shortcut keys typed in a text field are ignored', st.includes('Digitize') && (await page.locator('.pp-zoom').innerText()).includes('100%'),
      { st, value: await input.inputValue() });
  }
  await typeInto(page, 'axis_x_label', 'Wavelength (nm)');
  await typeInto(page, 'axis_y_label', 'Absorbance (AU)');
  await typeInto(page, 'ds_name', 'Sample A');
  record('dataset renamed in explorer', (await datasetNames(page)).includes('Sample A'), { names: await datasetNames(page) });

  // ------------------------------------------------------------ 5. Digitize two datasets
  let worst = 0;
  for (const p of G.sample_a) {
    await clickOriginal(page, p.px[0], p.px[1]);
    const c = lastClick(await status(page));
    worst = Math.max(worst, Math.abs(c.x - p.x) / tol.x, Math.abs(c.y - p.y) / tol.y);
  }
  st = await status(page);
  record('Sample A: 9 points digitized, values within 1.5 CSS px', st.includes('Points: 9') && worst <= 1, { worst_fraction_of_tolerance: +worst.toFixed(3) });
  await press(page, 'add_dataset');
  await typeInto(page, 'ds_name', 'Sample B');
  for (const p of G.sample_b) await clickOriginal(page, p.px[0], p.px[1]);
  st = await status(page);
  record('Sample B: added, active, 6 points', st.includes('Dataset: Sample B') && st.includes('Points: 15'), { st });
  await press(page, 'add_dataset');
  await typeInto(page, 'ds_name', 'Reference');
  record('third dataset created with next palette colour', (await datasetNames(page)).length === 3);
  await press(page, 'dsbtn_1');
  await shot(page, '03_digitization.png');

  // ------------------------------------------------------------ 6. CSV export
  let dl = await download(page);
  let rows = parseCsv(dl.text);
  record('CSV file name', dl.name === 'demo_spectrum_plotpoint.csv', { name: dl.name });
  record('CSV row 1: names in first cell of each pair, second cell blank; empty dataset excluded',
    JSON.stringify(rows[0]) === JSON.stringify(['Sample A', '', 'Sample B', '']), { row1: rows[0] });
  record('CSV row 2: shared axis labels repeated', JSON.stringify(rows[1]) === JSON.stringify(['Wavelength (nm)', 'Absorbance (AU)', 'Wavelength (nm)', 'Absorbance (AU)']), { row2: rows[1] });
  // Row i is compared with the i-th clicked point, so a sorted or reordered file fails here.
  let maxErr = 0;
  G.sample_a.forEach((p, i) => { const r = rows[2 + i]; maxErr = Math.max(maxErr, Math.abs(+r[0] - p.x) / tol.x, Math.abs(+r[1] - p.y) / tol.y); });
  G.sample_b.forEach((p, i) => { const r = rows[2 + i]; maxErr = Math.max(maxErr, Math.abs(+r[2] - p.x) / tol.x, Math.abs(+r[3] - p.y) / tol.y); });
  record('CSV values match true data within click tolerance, click order kept', maxErr <= 1 && rows.length === 11,
    { rows: rows.length, worst_fraction_of_tolerance: +maxErr.toFixed(3) });
  record('CSV short dataset padded with empty cells', rows[10][2] === '' && rows[10][3] === '', { last: rows[10] });
  record('CSV keeps full precision (no fixed 3-dp rounding)', rows.slice(2).some((r) => (r[0].split('.')[1] || '').length > 3), { sample: rows[2] });
  const toastText = await page.locator('[data-testid="stToast"]').allInnerTexts();
  record('export tells the user which datasets were left out', toastText.join(' ').includes("Left out (no points): 'Reference'"), { toastText });

  // ------------------------------------------------------------ 7. Undo / redo (keyboard)
  await shortcut(page, 'Control+z'); // undo rename of Reference
  await shortcut(page, 'Control+z'); // undo add dataset
  record('Ctrl+Z undoes the last two actions', (await datasetNames(page)).length === 2, { names: await datasetNames(page) });
  await shortcut(page, 'Control+Shift+z');
  record('Ctrl+Shift+Z redoes', (await datasetNames(page)).length === 3, { names: await datasetNames(page) });
  await shortcut(page, 'Control+Shift+z');
  record('redo restores the rename', (await datasetNames(page)).includes('Reference'));

  // ------------------------------------------------------------ 8. Visibility
  await page.locator('.st-key-dsvis_2 label').first().click();
  await idle(page);
  record('visibility checkbox hides Sample B', !(await page.locator('.st-key-dsvis_2 input').isChecked()));
  dl = await download(page);
  record('hidden dataset is still exported', parseCsv(dl.text)[0].includes('Sample B'));
  await page.locator('.st-key-dsvis_2 label').first().click();
  await idle(page);

  // ------------------------------------------------------------ 9. Select & delete a point
  await shortcut(page, 'v');
  record('V selects the Select tool', (await status(page)).includes('Select'));
  const target = G.sample_a[3];
  await clickOriginal(page, target.px[0], target.px[1]);
  const insp = await page.locator('.st-key-inspector').innerText();
  record('clicking a marker selects it', insp.includes('Selected Point') && insp.includes('Sample A #4'), { insp: insp.slice(-120) });
  await press(page, 'pt_delete');
  record('Delete point removes it', (await status(page)).includes('Points: 14'));
  await shortcut(page, 'Control+z');
  record('Undo restores the deleted point', (await status(page)).includes('Points: 15'));

  // ------------------------------------------------------------ 10. Zoom accuracy and pan
  await press(page, 'tb_zoom_in');
  record('zoom in → 150%', (await page.locator('.pp-zoom').innerText()) === '150%');
  await press(page, 'tb_zoom_in');
  const Lz = layout(2.0);
  const zp = G.sample_a[4]; // inside the 200% view (x 300-900, y 200-600)
  await clickOriginal(page, zp.px[0], zp.px[1], Lz);
  let c = lastClick(await status(page));
  const zerr = Math.hypot(c.px - zp.px[0], c.py - zp.px[1]);
  record('click accuracy at 200% zoom', zerr <= tol.px / 2, { err_px: +zerr.toFixed(3) });
  await shortcut(page, 'h');
  record('H selects Pan; cursor tool shown', (await status(page)).includes('Pan'));
  const a = await screenOf(page, 600, 400, Lz);
  await page.mouse.move(a.sx, a.sy); await page.mouse.down();
  await page.mouse.move(a.sx + 60, a.sy + 30, { steps: 6 }); await page.mouse.up();
  await idle(page);
  const scale = (Lz.rw / Lz.cw) * (a.box.width / BW);
  const panned = layout(2.0, [600 - 60 / scale, 400 - 30 / scale]);
  await shortcut(page, 'v');
  await clickOriginal(page, 600, 400, panned);
  c = lastClick(await status(page));
  const perr = Math.hypot(c.px - 600, c.py - 400);
  record('drag-pan moves the view by the dragged distance', perr <= tol.px, { err_px: +perr.toFixed(3) });
  await press(page, 'tb_fit');
  record('Fit returns to 100%', (await page.locator('.pp-zoom').innerText()) === '100%');

  // ------------------------------------------------------------ 11. Editable table (bonus)
  await shortcut(page, 'd');
  await press(page, 'dsbtn_1');
  const grid = page.locator('.st-key-datapanel [data-testid="stDataFrame"]');
  const gb = await grid.boundingBox();
  // columns: # (50 px) then X (flex). Row 1 is below the 24 px header.
  // Select the X cell of row 1, then type: the grid opens its editor on the first key.
  async function editFirstX(text) {
    await page.mouse.click(gb.x + 52, gb.y + 41); // first click focuses the grid ("#" cell, read-only)
    await page.waitForTimeout(300);
    await page.mouse.click(gb.x + gb.width * 0.3, gb.y + 41); // select the X cell
    await page.waitForTimeout(300);
    await page.keyboard.press(text[0]);
    await page.waitForTimeout(300);
    await page.keyboard.type(text.slice(1), { delay: 40 });
    await page.keyboard.press('Enter');
    await idle(page, 600);
  }
  await editFirstX('3'); // 3 nm lies far outside the image: must be rejected
  const toasts = (await page.locator('[data-testid="stToast"]').allInnerTexts()).join(' ');
  dl = await download(page);
  record('table edit far outside the image is rejected with a message', toasts.includes('lies far outside the image')
    && Math.abs(+parseCsv(dl.text)[2][0] - G.sample_a[0].x) <= tol.x, { toasts: toasts.slice(0, 120) });
  await editFirstX('333');
  dl = await download(page);
  rows = parseCsv(dl.text);
  record('editing X in the table updates the data (and marker)', rows[2][0] === '333', { row: rows[2] });
  await shortcut(page, 'Control+z');
  dl = await download(page);
  record('table edit is one undo step', Math.abs(+parseCsv(dl.text)[2][0] - G.sample_a[0].x) <= tol.x, { row: parseCsv(dl.text)[2] });

  // ------------------------------------------------------------ 12. Validation feedback
  await typeInto(page, 'ref_1_x', 'abc');
  let inspText = await page.locator('.st-key-inspector').innerText();
  record('invalid reference value shows an error and blocks calibration', inspText.includes("'abc' is not a number")
    && (await status(page)).includes('Invalid'), { st: await status(page) });
  await typeInto(page, 'ref_1_x', '650');
  record('fixing the value restores calibration', (await status(page)).includes('Cal: OK'));
  await page.locator('.st-key-axis_y_scale input').click();
  await page.getByRole('option', { name: 'Log₁₀' }).click();
  await idle(page);
  inspText = await page.locator('.st-key-inspector').innerText();
  record('log axis with a zero reference is rejected with a reason', inspText.includes('must be greater than 0'));
  await shortcut(page, 'Control+z');
  record('undo restores the linear Y axis', (await status(page)).includes('Cal: OK'));

  // ------------------------------------------------------------ 13. Delete dataset with confirmation
  await press(page, 'dsbtn_2');
  await press(page, 'ds_delete');
  record('delete asks for confirmation', (await page.locator('[data-testid="stDialog"]').innerText()).includes('Delete Sample B'));
  await shot(page, '05_delete_dialog.png');
  await page.locator('.st-key-del_ok button').first().click();
  await idle(page);
  record('dataset deleted', !(await datasetNames(page)).includes('Sample B'));
  await shortcut(page, 'Control+z');
  record('undo restores the dataset', (await datasetNames(page)).includes('Sample B'));

  // ------------------------------------------------------------ 14. Menus
  await page.locator('.st-key-menu_file button').first().click();
  await page.waitForTimeout(500);
  await shot(page, '04_file_menu.png');
  const menuText = await page.locator('[data-testid="stPopoverBody"]').innerText();
  record('File menu lists Open, Export CSV, New project', ['Open image', 'Export CSV', 'New project'].every((t) => menuText.includes(t)));
  await page.getByRole('button', { name: 'Open image…' }).click();
  await idle(page);
  record('File → Open image opens the upload dialog', (await page.locator('[data-testid="stDialog"]').innerText()).includes('Open image'));
  await page.keyboard.press('Escape');
  await idle(page);
  await page.locator('.st-key-menu_help button').first().click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'Keyboard shortcuts' }).click();
  await idle(page);
  record('Help → Keyboard shortcuts opens', (await page.locator('[data-testid="stDialog"]').innerText()).includes('Undo / Redo'));
  await page.keyboard.press('Escape');
  await idle(page);
  await page.locator('.st-key-menu_view button').first().click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'Zoom in' }).click();
  await idle(page);
  record('View → Zoom in works like the toolbar button', (await page.locator('.pp-zoom').innerText()) === '150%');
  await press(page, 'tb_fit');

  // ------------------------------------------------------------ 15. New project
  await page.locator('.st-key-menu_file button').first().click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'New project' }).click();
  await idle(page);
  await page.locator('.st-key-new_ok button').first().click();
  await idle(page, 600);
  record('File → New project (confirmed) returns to the upload screen', (await page.locator('.pp-drop-title').count()) === 1);

  record('no browser console errors', consoleErrors.length === 0, { errors: consoleErrors.slice(0, 5) });
  await browser.close();
  const passed = results.filter((r) => r.pass).length;
  console.log(`\n${passed}/${results.length} checks passed`);
  process.exit(passed === results.length ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(2); });
