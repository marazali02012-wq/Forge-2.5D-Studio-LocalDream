/* Drive a real HTTPS Studio invitation, then save the newly downloaded GLB and evidence. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const { join } = require('node:path');
const { chromium } = require('playwright');
const { validateBytes } = require('gltf-validator');

const [surface, photo, output, inviteFile] = process.argv.slice(2);
const qa = 'https://forge-upstash-relay-qa.onrender.com';
const main = 'https://forge-r70-editor-preview.onrender.com';
const rootPin = '1408ee749aba12de378078d47395bcbfd2803f28015e7b39bb5c7dbc09b63516';
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const read = file => fs.readFileSync(file);
assert(['qa', 'main'].includes(surface));
const invite = read(inviteFile).toString().trim();
assert.match(invite, /^[a-f0-9]{64}$/);
fs.mkdirSync(output, { recursive: true });

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.FORGE_CHROMIUM || '/usr/bin/chromium',
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  try {
    const page = await browser.newPage({ acceptDownloads: true, viewport: { width: 393, height: 852 },
      isMobile: true, hasTouch: true });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    if (surface === 'main') {
      const root = await page.goto(main + '/');
      assert.equal(root.status(), 200);
      assert.equal(digest(await root.body()), rootPin);
      await page.locator('#quickAi').click();
      await page.locator('#closeAiTools').waitFor({ state: 'visible' });
      await page.locator('#closeAiTools').click();
    }
    const entry = surface === 'qa' ? qa + '/qa/access#' : main + '/3d-test/#forge-pilot=';
    const claiming = surface === 'main'
      ? page.waitForResponse(qa + '/canary/session', { timeout: 90000 })
      : page.waitForURL(qa + '/qa/studio', { timeout: 90000 });
    await page.goto(entry + invite, { waitUntil: 'domcontentloaded' });
    const claimed = await claiming;
    if (claimed) assert.equal(claimed.status(), 200);
    const status = page.locator('#f3-state');
    const waitStatus = (prefix, timeout) => page.waitForFunction(expected => {
      const state = document.querySelector('#f3-state');
      return state && (state.dataset.kind === 'error' || state.textContent.startsWith(expected));
    }, prefix, { timeout });
    await waitStatus('Dosya seçerek başla.', 90000);
    assert.equal(await status.textContent(), 'Dosya seçerek başla.');
    await page.locator('#f3-panel').waitFor({ state: 'visible' });
    assert(!page.url().includes('#'));
    assert(await page.locator('#f3-settings').isHidden());
    assert(await page.locator('#f3-result').isHidden());
    assert.equal(await page.locator('#parts > button').count(), 0);
    const started = performance.now();
    const startedUtc = new Date().toISOString();
    await page.locator('#f3-image').setInputFiles(photo);
    await page.locator('#f3-preview').waitFor({ state: 'visible', timeout: 15000 }).catch(async error => {
      await page.screenshot({ path: join(output, 'selection-error.jpg'), quality: 84 });
      throw Error((await status.textContent()) + ' ' + errors.join(' ') + '\n' + error.message);
    });
    const endpoint = qa + (surface === 'qa' ? '/v1/generate' : '/canary/generate');
    const result = page.waitForResponse(r => r.url() === endpoint && r.request().method() === 'POST', { timeout: 280000 });
    await page.locator('#f3-run').click();
    const response = await result;
    assert.equal(response.status(), 200, (response.status() === 200 ? '' : await response.text()));
    await waitStatus('GLB hazır', 280000);
    assert.match(await status.textContent(), /^GLB hazır/);
    const waiter = page.waitForEvent('download');
    await page.locator('#f3-download').click();
    const download = await waiter;
    const file = join(output, 'generated.glb');
    await download.saveAs(file);
    const finishedUtc = new Date().toISOString();
    const seconds = Number(((performance.now() - started) / 1000).toFixed(3));
    const data = read(file);
    assert(seconds <= 300);
    assert.equal(data.toString('ascii', 0, 4), 'glTF');
    assert.equal(data.readUInt32LE(4), 2);
    assert.equal(data.readUInt32LE(8), data.length);
    assert.equal(digest(data), await response.headerValue('X-Forge-GLB-SHA256'));
    assert.equal(data.length, Number(await response.headerValue('Content-Length')));
    const validation = await validateBytes(new Uint8Array(data));
    assert.equal(validation.issues.numErrors, 0);
    assert.equal(validation.issues.numWarnings, 0);
    assert(validation.info.totalTriangleCount > 0);
    await page.screenshot({ path: join(output, 'download.jpg'), quality: 84 });
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#f3-open').click();
    await page.locator('#f3-panel').waitFor({ state: 'hidden' });
    assert.equal(await page.locator('#parts > button').count(), 1);
    await page.screenshot({ path: join(output, 'editor.jpg'), quality: 84 });
    for (const [name, angle] of [['side', Math.PI/2], ['back', Math.PI], ['diagonal', Math.PI/4]]) {
      await page.evaluate(value => { yaw=value; pitch=0.15; draw(); }, angle);
      await page.screenshot({ path: join(output, name + '.jpg'), quality: 84 });
    }
    assert.deepEqual(errors, []);
    const request = response.request();
    const uploaded = request.postDataBuffer();
    const requestHeaders = await request.allHeaders();
    const wireBytes = Number(requestHeaders['content-length']) || uploaded?.length || null;
    const record = { surface, startedUtc, finishedUtc, seconds, http: response.status(),
      filename: download.suggestedFilename(), original_bytes: fs.statSync(photo).size, original_sha256: digest(read(photo)),
      uploaded_bytes: wireBytes, uploaded_sha256: uploaded && digest(uploaded),
      bytes: data.length, sha256: digest(data), triangles: validation.info.totalTriangleCount,
      khronos: validation.issues, opened_in_editor: true };
    fs.writeFileSync(join(output, 'result.json'), JSON.stringify(record, null, 2) + '\n');
    console.log(JSON.stringify(record));
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error.message.replaceAll(invite, '[private invite]'));
  process.exitCode = 1;
});
