// Functional check of the device test page (verification/f01/device_perf) in
// desktop Chromium at a phone-sized viewport. It exercises the page logic only:
// quick run, long run, touch-like rotate/zoom, two edits, GLB export, re-import
// and the zip download. It is NOT a phone measurement; FPS here is SwiftShader.
// The platform's db and downloads capabilities are stubbed and recorded.
//
// Usage: node device_page_qa.mjs THREE_PACKAGE_DIR OUT_DIR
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
    const downloads = {
      save: async ({filename, data}) => {
        const bytes = new Uint8Array(await data.arrayBuffer());
        let bin = '';
        for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
        window.__saves.push({filename, base64: btoa(bin)});
        return {status: 'saved'};
      },
    };
    window.claude = {use: async name => (name === 'db' ? db : name === 'downloads' ? downloads : null)};
  });
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.href.startsWith(CDN)) {
      return route.fulfill({contentType: 'text/javascript', body: fs.readFileSync(path.join(threeDir, url.href.slice(CDN.length)))});
    }
    if (url.host === 'forge.local') {
      const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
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
  await page.click('#full');
  await page.waitForFunction(() => /Kalan/.test(document.getElementById('interactStatus').textContent), null, {timeout: 120000});
  for (let i = 0; i < 2; i++) {
    await page.mouse.move(cx - 60, cy);
    await page.mouse.down();
    for (let k = 0; k < 8; k++) await page.mouse.move(cx - 60 + k * 15, cy + k * 4);
    await page.mouse.up();
  }
  await page.waitForFunction(() => /Tam test bitti|Tam test durdu/.test(document.getElementById('fullStatus').textContent), null, {timeout: 900000});
  const fullStatus = await page.evaluate(() => document.getElementById('fullStatus').textContent);
  assert.match(fullStatus, /bitti/, fullStatus);
  const after = (await page.evaluate(() => window.__writes)).slice(before);
  const full = after.find(w => w.kind === 'full-f0109')?.results?.[0];
  assert(full, 'full test record missing');
  const shots = after.filter(w => typeof w.jpeg === 'string');
  assert.equal(shots.length, quick.rows.length);
  assert(shots.every(x => x.jpeg.startsWith('data:image/jpeg') && x.jpeg.length > 2000), 'empty phone-side pictures');
  shots.forEach((x, i) => fs.writeFileSync(path.join(outDir, `shot-${i + 1}.jpg`), Buffer.from(x.jpeg.split(',')[1], 'base64')));
  assert(full.switching.geometriesConstant, 'GPU geometries grow while switching models: ' + JSON.stringify(full.switching.samples));
  assert(Array.isArray(full.editor) && full.editor.length === 3, 'editor bench: ' + JSON.stringify(full.editor));
  assert(full.editor.every(r => r.fps > 0 && r.triangles > 50000), JSON.stringify(full.editor));
  assert.equal(full.shotsSaved, quick.rows.length);
  const fullReport = {status: fullStatus, switching: full.switching, editor: full.editor, shots: shots.length,
    interactionExport: full.interaction?.export};
  fs.writeFileSync(path.join(outDir, 'device-page-full.json'), JSON.stringify(fullReport, null, 1));
  console.log(JSON.stringify(fullReport));
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
