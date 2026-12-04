// M1 browser verification of the canvas prototype (Playwright + Chromium).
//
// Usage:  streamlit run prototype/canvas_prototype.py --server.port 8599 --server.headless true
//         node tests/e2e/canvas_e2e.js http://localhost:8599
//
// Each check clicks the exact screen position of a known target (original-image
// pixel centre) and compares the coordinates recorded by the app.
const { chromium } = require('playwright');

const URL = process.argv[2] || 'http://localhost:8599';
const results = [];
const consoleErrors = [];

function record(name, pass, detail) {
  results.push({ name, pass, detail });
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}  ${JSON.stringify(detail)}`);
}

async function readDebug(page) {
  const text = await page.locator('[data-testid="stCode"] code').last().innerText();
  return JSON.parse(text);
}

async function settle(page, prevRuns, predicate = () => true, timeout = 15000) {
  const start = Date.now();
  let d;
  while (Date.now() - start < timeout) {
    try {
      d = await readDebug(page);
      if (d.runs > prevRuns && predicate(d)) {
        await page.waitForTimeout(400);
        const again = await readDebug(page);
        if (again.runs === d.runs) return again;
      }
    } catch (e) { /* page mid-render */ }
    await page.waitForTimeout(150);
  }
  throw new Error(`timeout waiting for rerun (prev runs ${prevRuns}, last ${d && d.runs})`);
}

async function imageBox(page) {
  const frame = page.frameLocator('iframe[title*="streamlit_image_coordinates"]');
  const img = frame.locator('#image');
  await img.waitFor({ state: 'visible' });
  await page.waitForFunction(() => {
    const f = document.querySelector('iframe[title*="streamlit_image_coordinates"]');
    const im = f && f.contentDocument && f.contentDocument.getElementById('image');
    return im && im.complete && im.naturalWidth > 0 && im.getBoundingClientRect().width > 0;
  });
  return await img.boundingBox();
}

function screenPoint(box, L, X, Y) {
  const bx = L.ox + (X - L.x0) * L.rw / L.cw;
  const by = L.oy + (Y - L.y0) * L.rh / L.ch;
  return [box.x + bx * box.width / L.bw, box.y + by * box.height / L.bh];
}

async function clickOriginal(page, X, Y) {
  const before = await readDebug(page);
  let box = await imageBox(page);
  let [sx, sy] = screenPoint(box, before.layout, X, Y);
  const vh = page.viewportSize().height;
  if (sy < 40 || sy > vh - 40) {  // scroll the target into view first
    await page.evaluate((dy) => {
      const main = document.querySelector('[data-testid="stMain"]') || document.scrollingElement;
      main.scrollBy(0, dy);
      window.scrollBy(0, dy);
    }, sy - vh / 2);
    await page.waitForTimeout(300);
    box = await imageBox(page);
    [sx, sy] = screenPoint(box, before.layout, X, Y);
  }
  await page.mouse.click(sx, sy);
  return settle(page, before.runs);
}

async function clickButton(page, label) {
  const before = await readDebug(page);
  await page.getByRole('button', { name: label, exact: true }).click();
  return settle(page, before.runs);
}

async function chooseRadio(page, label) {
  const before = await readDebug(page);
  await page.getByText(label, { exact: true }).click();
  return settle(page, before.runs);
}

// Max error allowed: one CSS pixel expressed in original pixels (click quantisation).
function tolerance(L, box) { return (L.cw / L.rw) * (L.bw / box.width); }

async function accuracyRun(page, label) {
  let d = await clickButton(page, 'Clear');
  const box = await imageBox(page);
  const tol = tolerance(d.layout, box);
  let maxErr = 0;
  const errs = [];
  const signed = [];
  for (const [tx, ty] of d.targets) {
    const visible = tx >= d.layout.x0 && tx <= d.layout.x0 + d.layout.cw && ty >= d.layout.y0 && ty <= d.layout.y0 + d.layout.ch;
    if (!visible) continue;
    d = await clickOriginal(page, tx, ty);
    const [px, py] = d.points[d.points.length - 1];
    const err = Math.hypot(px - tx, py - ty);
    errs.push(+err.toFixed(3));
    signed.push([+(px - tx).toFixed(3), +(py - ty).toFixed(3)]);
    maxErr = Math.max(maxErr, err);
  }
  record(`accuracy: ${label}`, maxErr <= tol, {
    displayed_px: Math.round(box.width), max_err_orig_px: +maxErr.toFixed(3), tolerance_orig_px: +tol.toFixed(3),
    errors: errs, signed_dx_dy: signed, payload_x: d.last_payload && d.last_payload.x,
  });
  return d;
}

async function openPage(browser, width, height, dpr) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: dpr });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => consoleErrors.push(String(e)));
  await page.goto(URL);
  await page.locator('[data-testid="stCode"]').waitFor();
  await imageBox(page);
  return { ctx, page };
}

(async () => {
  const browser = await chromium.launch();

  // 1-3: accuracy at several window sizes and pixel ratios
  for (const [w, h, dpr] of [[1440, 900, 1], [1100, 800, 1], [1920, 1080, 1], [1440, 900, 2]]) {
    const { ctx, page } = await openPage(browser, w, h, dpr);
    await accuracyRun(page, `${w}x${h} DPR${dpr}`);
    if (w === 1440 && dpr === 1) {
      // 4: resize the displayed image without reloading (narrow column)
      const before = await readDebug(page);
      const slider = page.getByRole('slider');
      await slider.focus();
      for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowLeft');
      await settle(page, before.runs);
      await page.waitForTimeout(800);
      await accuracyRun(page, 'column narrowed to 60% (live resize)');
      await page.setViewportSize({ width: 1000, height: 800 });
      await page.waitForTimeout(1200);
      await accuracyRun(page, 'window resized to 1000px after load');
    }
    await ctx.close();
  }

  const { ctx, page } = await openPage(browser, 1440, 900, 1);

  // 5: reruns must not duplicate points (safe pattern)
  let d = await clickButton(page, 'Clear');
  d = await clickOriginal(page, 600.5, 400.5);
  const n = d.points.length;
  for (let i = 0; i < 5; i++) d = await clickButton(page, 'Rerun');
  d = await chooseRadio(page, 'pan');
  d = await chooseRadio(page, 'click');
  d = await clickButton(page, 'Zoom +');
  d = await clickButton(page, 'Fit');
  record('reruns do not duplicate points (safe)', d.points.length === n, { before: n, after: d.points.length, runs: d.runs });

  // 5b: two clicks on the same spot are two genuine points (not swallowed by dedup)
  d = await clickOriginal(page, 600.5, 400.5);
  record('identical repeated click is recorded again', d.points.length === n + 1, { count: d.points.length });

  // 6: naive pattern demonstrates the bug the guard prevents
  d = await clickButton(page, 'Clear');
  d = await chooseRadio(page, 'naive');
  d = await clickOriginal(page, 150.5, 120.5);
  const afterClick = d.points.length;
  for (let i = 0; i < 3; i++) d = await clickButton(page, 'Rerun');
  record('naive pattern duplicates on rerun (control experiment)', d.points.length > afterClick,
    { after_click: afterClick, after_3_reruns: d.points.length });
  d = await chooseRadio(page, 'safe');
  d = await clickButton(page, 'Clear');

  // 7: zoom accuracy
  for (let i = 0; i < 3; i++) d = await clickButton(page, 'Zoom +');
  record('zoom level reached x3', d.zoom === 3, { zoom: d.zoom, view: d.layout });
  await accuracyRun(page, 'zoom x3');
  for (let i = 0; i < 3; i++) d = await clickButton(page, 'Zoom +');
  await accuracyRun(page, `zoom x${(await readDebug(page)).zoom}`);

  // 8: drag-pan, then click accuracy in the panned view
  d = await clickButton(page, 'Fit');
  d = await clickButton(page, 'Zoom +');
  d = await clickButton(page, 'Zoom +'); // x2
  d = await chooseRadio(page, 'pan');
  const box = await imageBox(page);
  const L0 = d.layout;
  const pointsBeforePan = d.points.length;
  const sx = box.x + box.width / 2, sy = box.y + box.height / 2;
  const before = await readDebug(page);
  await page.mouse.move(sx, sy);
  await page.mouse.down();
  await page.mouse.move(sx + 200, sy + 100, { steps: 8 });
  await page.mouse.up();
  d = await settle(page, before.runs, (x) => x.layout.x0 !== L0.x0);
  const expectDx = -200 * (L0.cw / L0.rw) * (L0.bw / box.width);
  const expectDy = -100 * (L0.ch / L0.rh) * (L0.bh / box.height);
  const gotDx = d.layout.x0 - L0.x0, gotDy = d.layout.y0 - L0.y0;
  record('drag-pan moves the view by the dragged distance', Math.abs(gotDx - expectDx) < 2 && Math.abs(gotDy - expectDy) < 2,
    { expected: [+expectDx.toFixed(2), +expectDy.toFixed(2)], got: [+gotDx.toFixed(2), +gotDy.toFixed(2)] });
  record('pan adds no points', d.points.length === pointsBeforePan, { before: pointsBeforePan, after: d.points.length });
  d = await chooseRadio(page, 'click');
  await accuracyRun(page, 'after pan (zoom x2)');

  record('streamlit version', d.streamlit === '1.68.0', { version: d.streamlit });
  await ctx.close();
  await browser.close();

  record('no browser console errors', consoleErrors.length === 0, { errors: consoleErrors.slice(0, 5) });
  const failed = results.filter((r) => !r.pass);
  console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
