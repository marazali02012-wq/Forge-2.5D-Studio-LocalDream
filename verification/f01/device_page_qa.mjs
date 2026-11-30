// Functional check of the device test page (verification/f01/device_perf) in
// desktop Chromium at a phone-sized viewport. It exercises the page logic only:
// quick run, long run, touch-like rotate/zoom, two edits, GLB export, re-import
// and the zip download. It is NOT a phone measurement; FPS here is SwiftShader.
// The platform's db and downloads capabilities are stubbed and recorded.
// The strict full test must also stop, with an actionable message and nothing measured saved,
// when the screen goes off mid-run, when the view has no downloads, and when the Claude Android
// app cannot write files (downloads code host_unavailable).
//
// Generate Forge_R70_34_Studio.html with ai_import_patch.mjs and connected_patch.mjs first.
// Usage from the repository root: node verification/f01/device_page_qa.mjs THREE_PACKAGE_DIR OUT_DIR
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright';

const [threeDir, outDir] = process.argv.slice(2);
assert(threeDir && outDir, 'usage: device_page_qa.mjs THREE_PACKAGE_DIR OUT_DIR');
fs.mkdirSync(outDir, {recursive: true});
const page_dir = path.join(path.dirname(fileURLToPath(import.meta.url)), 'device_perf');
const CDN = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
const manifest = JSON.parse(fs.readFileSync(path.join(page_dir, 'models/manifest.json')));

const browser = await chromium.launch({args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']});
try {
  const context = await browser.newContext({viewport: {width: 412, height: 915}, deviceScaleFactor: 1, hasTouch: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await page.addInitScript(() => {
    window.__writes = [];
    window.__saves = [];
    const db = {
      collection: () => ({
        add: async doc => { window.__writes.push(JSON.parse(JSON.stringify(doc))); return {id: String(window.__writes.length)}; },
        orderBy: () => ({limit: () => ({onSnapshot: cb => cb({empty: true, docs: [], metadata: {fromCache: false}})})}),
      }),
    };
    // 'ok' saves; 'null' = the view has no downloads; any other value = save() rejects with that code.
    window.__downloadMode = 'ok';
    const downloads = {
      save: async ({filename, data}) => {
        if (window.__downloadMode !== 'ok') throw {code: window.__downloadMode, message: 'stubbed refusal'};
        const bytes = new Uint8Array(await data.arrayBuffer());
        let bin = '';
        for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
        window.__saves.push({filename, base64: btoa(bin)});
        return {status: 'saved'};
      },
    };
    window.claude = {use: async name => (name === 'db' ? db
      : name === 'downloads' ? (window.__downloadMode === 'null' ? null : downloads) : null)};
  });
  // 'csp' serves the editor with a policy that blocks injected scripts: a view that cannot host the bench.
  let editorMode = 'ok';
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.href.startsWith(CDN)) {
      return route.fulfill({contentType: 'text/javascript', body: fs.readFileSync(path.join(threeDir, url.href.slice(CDN.length)))});
    }
    if (url.host === 'forge.local') {
      const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
      if (file === 'editor.html') {
        const headers = editorMode === 'csp' ? {'Content-Security-Policy': "script-src 'none'"} : {};
        return route.fulfill({contentType: 'text/html', headers, path: 'Forge_R70_34_Studio.html'});
      }
      if (manifest.some(model => model.file === file)) {
        const name = path.basename(file, '.b64.txt');
        // High-detail deliveries (F01.10 user decision) live apart from the <= 60k mobile set.
        const mobile = path.join(page_dir, '..', 'evidence', 'models', name);
        const model = fs.existsSync(mobile) ? mobile : path.join(page_dir, '..', 'evidence', 'models-high', name);
        return route.fulfill({contentType: 'text/plain', body: fs.readFileSync(model).toString('base64')});
      }
      const full = path.join(page_dir, file);
      if (!full.startsWith(page_dir) || !fs.existsSync(full)) return route.fulfill({status: 404});
      const type = (file.endsWith('.html') ? 'text/html' : file.endsWith('.json') ? 'application/json' : 'text/plain') + '; charset=utf-8';
      return route.fulfill({contentType: type, body: fs.readFileSync(full)});
    }
    return route.fulfill({status: 204, body: ''});  // fonts etc.: not needed offline
  });
  // https like the real artifact: crypto.subtle (model SHA-256 check) exists only in secure contexts.
  await page.goto('https://forge.local/?selftest');
  await page.waitForFunction(() => /model hazır/.test(document.getElementById('status').textContent), null, {timeout: 60000})
    .catch(async e => { console.error(JSON.stringify({errors, status: await page.evaluate(() => document.getElementById('status').textContent)})); throw e; });

  await page.click('#start');
  await page.waitForFunction(() => /kaydedildi|durdu/.test(document.getElementById('status').textContent), null, {timeout: 600000});
  const quick = await page.evaluate(() => ({status: document.getElementById('status').textContent,
    rows: [...document.querySelectorAll('#current tr')].map(tr => [...tr.cells].map(td => td.textContent))}));
  assert.match(quick.status, /kaydedildi/, quick.status);

  await page.click('#long');
  await page.waitForFunction(() => /İlk 30 sn|durdu/.test(document.getElementById('longStatus').textContent), null, {timeout: 600000});
  const long = await page.evaluate(() => ({status: document.getElementById('longStatus').textContent,
    points: document.querySelector('#spark polyline')?.getAttribute('points')}));
  assert.match(long.status, /İlk 30 sn/, long.status);

  await page.click('#interact');
  await page.waitForFunction(() => /Kalan/.test(document.getElementById('interactStatus').textContent), null, {timeout: 120000});
  await page.locator('#view').scrollIntoViewIfNeeded();
  const box = await page.locator('#view').boundingBox();
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  for (let i = 0; i < 3; i++) {  // rotate drags and wheel zoom while the timer runs
    await page.mouse.move(cx - 60, cy);
    await page.mouse.down();
    for (let k = 0; k < 8; k++) await page.mouse.move(cx - 60 + k * 15, cy + k * 4);
    await page.mouse.up();
    await page.mouse.wheel(0, i % 2 ? 240 : -240);
  }
  await page.waitForFunction(() => !document.getElementById('export').disabled, null, {timeout: 120000});
  await page.click('#editScale');
  await page.click('#editTurn');
  await page.click('#export');
  await page.waitForFunction(() => /indirildi|başarısız|yapılmadı/.test(document.getElementById('interactStatus').textContent), null, {timeout: 120000});
  const interaction = await page.evaluate(() => document.getElementById('interactStatus').textContent);
  assert.match(interaction, /indirildi/, interaction);

  const overflow = await page.evaluate(() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth));
  const writes = await page.evaluate(() => window.__writes);
  const saves = await page.evaluate(() => window.__saves);
  await page.screenshot({path: path.join(outDir, 'device-page-412.png'), fullPage: true});
  assert.equal(saves.length, 1);
  fs.writeFileSync(path.join(outDir, saves[0].filename), Buffer.from(saves[0].base64, 'base64'));
  const kinds = writes.map(w => w.kind);
  const report = {quickRows: quick.rows.length, quick: quick.rows, long: long.status, interaction, overflowPx: overflow,
    writes: kinds, interactionRecord: writes.find(w => w.kind === 'interaction')?.results?.[0],
    longRecord: writes.find(w => w.kind === 'long-run')?.results?.[0], download: saves[0].filename, errors};
  fs.writeFileSync(path.join(outDir, 'device-page-qa.json'), JSON.stringify(report, null, 1));
  console.log(JSON.stringify(report));
  assert.deepEqual(kinds, ['forge-models', 'long-run', 'interaction']);
  assert.equal(overflow, 0);
  assert.deepEqual(errors, []);

  // F01.09 one-button full test: interaction, quick test with phone-side pictures, model
  // switching (GPU objects must stay constant: no leak), the real editor, long run.
  const before = writes.length;
  const cdp = await context.newCDPSession(page);
  const touch = (type, ...touchPoints) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints});
  // One-finger rotate and two-finger pinch on the canvas once the 30 s touch phase is running.
  const gestures = async () => {
    await page.waitForFunction(() => /Kalan/.test(document.getElementById('interactStatus').textContent), null, {timeout: 120000});
    await page.locator('#view').scrollIntoViewIfNeeded();
    const touchBox = await page.locator('#view').boundingBox();
    const tx = Math.round(touchBox.x + touchBox.width / 2);
    const ty = Math.round(touchBox.y + touchBox.height / 2);
    await touch('touchStart', {x: tx - 45, y: ty});
    await touch('touchMove', {x: tx + 10, y: ty + 20});
    await touch('touchEnd');
    await touch('touchStart', {x: tx - 25, y: ty, id: 1}, {x: tx + 25, y: ty, id: 2});
    await touch('touchMove', {x: tx - 70, y: ty, id: 1}, {x: tx + 70, y: ty, id: 2});
    await touch('touchEnd');
  };
  const fullEnded = () => page.waitForFunction(() => /Tam test bitti|Tam test durdu/.test(document.getElementById('fullStatus').textContent), null, {timeout: 900000});
  await page.click('#full');
  await gestures();
  await fullEnded();
  const fullStatus = await page.evaluate(() => document.getElementById('fullStatus').textContent);
  assert.match(fullStatus, /bitti/, fullStatus);
  const after = (await page.evaluate(() => window.__writes)).slice(before);
  const full = after.find(w => w.kind === 'full-f0109')?.results?.[0];
  assert(full, 'full test record missing');
  assert.deepEqual(full.quick?.map(row => row.sha256), manifest.map(model => model.sha256), 'full record must include every measured model hash');
  assert.equal(full.longRun?.windows.length, 4, 'full record must include the sustained run');
  assert(full.interaction.touchRotated && full.interaction.touchPinched);
  assert(full.interaction.rotationRadians > 0 && full.interaction.zoomRange > 1);
  const shots = after.filter(w => typeof w.jpeg === 'string');
  assert.equal(shots.length, quick.rows.length);
  assert(shots.every(x => x.jpeg.startsWith('data:image/jpeg') && x.jpeg.length > 2000), 'empty phone-side pictures');
  shots.forEach((x, i) => fs.writeFileSync(path.join(outDir, `shot-${i + 1}.jpg`), Buffer.from(x.jpeg.split(',')[1], 'base64')));
  assert(full.switching.geometriesConstant, 'GPU geometries grow while switching models: ' + JSON.stringify(full.switching.samples));
  assert(Array.isArray(full.editor) && full.editor.length === 3, 'editor bench: ' + JSON.stringify(full.editor));
  assert(full.editor.every(r => r.fps > 0 && r.triangles > 50000), JSON.stringify(full.editor));
  assert.equal(full.shotsSaved, quick.rows.length);
  // Whether the page could keep the screen on is part of the record (Android WebView may refuse).
  assert(typeof full.wakeLock === 'string' && full.wakeLock.length > 0, 'wake lock state missing: ' + full.wakeLock);
  const fullReport = {status: fullStatus, ...full, shots: shots.length};
  const successfulRuns = (await page.evaluate(() => window.__writes)).filter(w => w.kind === 'full-f0109').length;
  await page.screenshot({path: path.join(outDir, 'device-full-completed.png'), fullPage: true});
  await page.click('#full');
  await page.waitForFunction(() => /1\/5/.test(document.getElementById('fullStatus').textContent), null, {timeout: 120000});
  await page.waitForFunction(() => /Tam test bitti|Tam test durdu/.test(document.getElementById('fullStatus').textContent), null, {timeout: 120000});
  const noTouchStatus = await page.locator('#fullStatus').textContent();
  assert.match(noTouchStatus, /durdu.*dokunma/i);
  assert.equal((await page.evaluate(() => window.__writes)).filter(w => w.kind === 'full-f0109').length, successfulRuns);
  await page.screenshot({path: path.join(outDir, 'device-full-rejected.png'), fullPage: true});

  const writesSince = async mark => (await page.evaluate(() => window.__writes)).slice(mark).map(w => w.kind ?? 'shot');
  const fullStatusNow = () => page.locator('#fullStatus').textContent();
  // A preflight stop shows no step text first: clear the previous run's verdict before starting.
  const startFull = async () => {
    await page.evaluate(() => { document.getElementById('fullStatus').textContent = ''; });
    await page.click('#full');
  };
  // What the phone shows when a run stops: the top of the page (model view, verdict, buttons).
  const verdictShot = async name => {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({path: path.join(outDir, name)});
  };

  // Screen goes off while a quick-test window is being measured (a phone that dims and locks):
  // the run stops with the reason, and no measurement, picture or full record is saved.
  let mark = (await page.evaluate(() => window.__writes)).length;
  await startFull();
  await gestures();
  await page.waitForFunction(first => /2\/5/.test(document.getElementById('fullStatus').textContent)
    && document.getElementById('hudModel').textContent === first, manifest[0].name, {timeout: 120000});
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
    Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
    document.dispatchEvent(new Event('visibilitychange'));
    delete document.hidden;
    delete document.visibilityState;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await fullEnded();
  const screenOffStatus = await fullStatusNow();
  assert.match(screenOffStatus, /durdu.*ekran kapandı.*10 dk/i, screenOffStatus);
  await verdictShot('device-full-screen-off.png');
  assert.deepEqual(await writesSince(mark), ['interaction'], 'nothing measured may be saved once the screen went off');

  // The view has no downloads: stop before the touch phase, so no phone time is spent.
  await page.evaluate(() => { window.__downloadMode = 'null'; });
  mark = (await page.evaluate(() => window.__writes)).length;
  const preflightStart = Date.now();
  await startFull();
  await fullEnded();
  const noDownloadStatus = await fullStatusNow();
  assert.match(noDownloadStatus, /durdu.*indirme/i, noDownloadStatus);
  await verdictShot('device-full-no-downloads.png');
  assert.deepEqual(await writesSince(mark), [], 'a run without downloads must stop before measuring');
  assert(Date.now() - preflightStart < 15000, 'the downloads preflight must fail fast');
  await page.evaluate(() => { window.__downloadMode = 'ok'; });

  // The view cannot host the editor bench (a policy blocks its hook): stop before the touch phase
  // instead of at step 4, about four minutes into the run.
  editorMode = 'csp';
  mark = (await page.evaluate(() => window.__writes)).length;
  const editorStart = Date.now();
  await startFull();
  await fullEnded();
  const editorStatus = await fullStatusNow();
  editorMode = 'ok';
  assert.match(editorStatus, /durdu.*editörü bu görünümde açılamıyor.*Chrome/i, editorStatus);
  await verdictShot('device-full-no-editor.png');
  assert.deepEqual(await writesSince(mark), [], 'a view without the editor must stop before measuring');
  assert(Date.now() - editorStart < 60000, 'the editor preflight must fail fast');

  // The Claude Android app that cannot write files (host_unavailable): stop at the download with
  // the remedy (the same link in the phone's Chrome), never a vague "could not verify".
  await page.evaluate(() => { window.__downloadMode = 'host_unavailable'; });
  mark = (await page.evaluate(() => window.__writes)).length;
  await startFull();
  await gestures();
  await fullEnded();
  const hostStatus = await fullStatusNow();
  assert.match(hostStatus, /durdu.*Chrome/i, hostStatus);
  await verdictShot('device-full-host-unavailable.png');
  const hostWrites = (await page.evaluate(() => window.__writes)).slice(mark);
  assert.deepEqual(hostWrites.map(w => w.kind ?? 'shot'), ['interaction']);
  assert.equal(hostWrites[0].results[0].export.download, 'host_unavailable');
  await page.evaluate(() => { window.__downloadMode = 'ok'; });
  assert.equal((await page.evaluate(() => window.__writes)).filter(w => w.kind === 'full-f0109').length, successfulRuns);

  // The simulated policy also blocks the editor's own scripts; the browser logs those violations.
  // They are the simulation itself (no other step sets script-src 'none'); anything else fails.
  const simulated = errors.filter(e => /script-src 'none'/.test(e));
  assert.deepEqual(errors.filter(e => !simulated.includes(e)), []);
  const negatives = {noTouchStatus, screenOffStatus, noDownloadStatus, editorStatus, hostStatus,
    simulatedPolicyMessages: simulated.length};
  fs.writeFileSync(path.join(outDir, 'device-page-full.json'), JSON.stringify({...fullReport, ...negatives}, null, 1));
  console.log(JSON.stringify({...fullReport, ...negatives}));
} finally {
  await browser.close();
}
