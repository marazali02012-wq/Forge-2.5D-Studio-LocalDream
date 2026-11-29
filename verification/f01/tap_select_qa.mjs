// F01.10 tap-to-select in the real editor (Forge_R70_34_Studio.html), desktop Chromium.
// Loads the pinned transformers.js and SAM2.1 tiny fp16 from the network (as a phone would),
// taps the object, takes the preselected candidate and checks what "Üret" uploads: a PNG whose
// alpha is the cut-out (written to OUT_DIR for comparison with the Python SAM2 cut-out).
// Usage (repo root, after ai_import_patch.mjs + connected_patch.mjs):
//   node verification/f01/tap_select_qa.mjs IMAGE OUT_DIR x,y [x,y ...]   (taps relative 0..1)
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {chromium} from 'playwright';

const [image, outDir, ...taps] = process.argv.slice(2);
assert(image && outDir && taps.length, 'usage: tap_select_qa.mjs IMAGE OUT_DIR x,y ...');
fs.mkdirSync(outDir, {recursive: true});
const browser = await chromium.launch();
try {
  const page = await (await browser.newContext({viewport: {width: 412, height: 915}})).newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let upload = null;
  await page.route('https://forge.local/**', route => route.fulfill({contentType: 'text/html', path: 'Forge_R70_34_Studio.html'}));
  await page.route('https://fake-forge.test/**', async route => {
    upload = {type: route.request().headers()['content-type'], body: route.request().postDataBuffer()};
    return route.fulfill({status: 400, contentType: 'application/json', body: JSON.stringify({error: 'QA: upload captured'})});
  });
  await page.goto('https://forge.local/');
  await page.evaluate(() => { window.confirm = () => true; document.getElementById('forgeKaggleDialog').showModal(); });
  await page.setInputFiles('#forgeKaggleImage', image);
  await page.click('#forgeTapOpen');
  await page.waitForFunction(() => !document.getElementById('forgeTapPanel').hidden);
  const box = await page.locator('#forgeTapCanvas').boundingBox();
  for (const t of taps) {
    const [x, y] = t.split(',').map(Number);
    await page.mouse.click(box.x + x * box.width, box.y + y * box.height);
  }
  const started = Date.now();
  await page.click('#forgeTapRun');
  await page.waitForFunction(() => !document.getElementById('forgeTapUse').disabled
    || /çıkarılamadı/.test(document.getElementById('forgeTapStatus').textContent), null, {timeout: 900000});
  const seconds = Math.round((Date.now() - started) / 1000);
  const status = await page.locator('#forgeTapStatus').textContent();
  assert.doesNotMatch(status, /çıkarılamadı/, status);
  const choices = await page.$$eval('#forgeTapChoices button', b => b.map(x => ({text: x.textContent, pressed: x.getAttribute('aria-pressed')})));
  await page.locator('#forgeTapPanel').screenshot({path: path.join(outDir, 'tap-panel.png')});
  await page.click('#forgeTapUse');
  await page.waitForFunction(() => /kesit hazır/.test(document.getElementById('forgeKaggleStatus').textContent), null, {timeout: 60000});
  const cut = await page.evaluate(() => forgeTapCutout.box);
  await page.fill('#forgeKaggleServer', 'https://fake-forge.test/');
  await page.fill('#forgeKaggleAccess', 'qa-not-a-secret');
  await page.click('#forgeKaggleStart');
  await page.waitForFunction(() => /QA: upload captured/.test(document.getElementById('forgeKaggleStatus').textContent), null, {timeout: 60000});
  assert(upload, 'nothing uploaded');
  assert.equal(upload.type, 'image/png');
  fs.writeFileSync(path.join(outDir, 'uploaded.png'), upload.body);
  const report = {seconds_model_and_cut: seconds, choices, box: cut, upload_bytes: upload.body.length, errors};
  fs.writeFileSync(path.join(outDir, 'tap-select.json'), JSON.stringify(report, null, 1));
  console.log(JSON.stringify(report));
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
