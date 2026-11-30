// The real R70.34 editor against the real Worker module, the way the phone will use it:
// the page is served by the Worker itself (https, same origin), the dialog's server
// field is pre-filled with that origin, the access key is typed, a browser-encoded
// picture is uploaded, the job is polled to "ready", and the verified GLB is imported.
// Kaggle is the local double from worker_doubles.mjs: NO real compute, no account.
// The served model is a real F01 mobile GLB (armor). Phone-sized touch viewport.
//
// Usage: node worker_editor_qa.mjs EDITOR_HTML OUT_DIR
//   (EDITOR_HTML: Forge_R70_34_Studio.html built by ai_import_patch.mjs + connected_patch.mjs)
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import {chromium} from 'playwright';
import worker from '../../studio/cloud-ai/worker/forge_worker.mjs';
import {MODEL, TOKEN, KV, kaggleDouble, goodReport} from './worker_doubles.mjs';

const [editorHtml, out] = process.argv.slice(2);
assert(editorHtml && out, 'usage: worker_editor_qa.mjs EDITOR_HTML OUT_DIR');
fs.mkdirSync(out, {recursive: true});
const ORIGIN = 'https://forge-worker.test';
const env = {JOBS: new KV(), KAGGLE_OWNER: 'fixture', KAGGLE_API_TOKEN: 'KGAT_test-token', FORGE_ACCESS_TOKEN: TOKEN,
  ALLOWED_ORIGINS: '', MAX_ACTIVE: '1', MAX_NEW_PER_DAY: '1', CLAIM_WAIT_MS: '20'};
await env.JOBS.put('site:editor', fs.readFileSync(editorHtml, 'utf8'));
const k = kaggleDouble({statusSeq: [{}, {status: 1}, {status: 2}]});
const seen = [];

const browser = await chromium.launch({args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']});
try {
  const context = await browser.newContext({viewport: {width: 412, height: 915}, deviceScaleFactor: 1,
    hasTouch: true, isMobile: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.accept());
  await page.addInitScript(() => {               // the dialog polls every 15 s; keep the test short
    const original = window.setTimeout;
    window.setTimeout = (fn, ms, ...a) => original(fn, ms === 15000 ? 150 : ms, ...a);
  });
  await page.route(ORIGIN + '/**', async route => {
    const r = route.request();
    const response = await worker.fetch(new Request(r.url(), {method: r.method(), headers: r.headers(),
      body: r.postDataBuffer() ?? undefined}), env, {}, k.fetch);
    const path = new URL(r.url()).pathname;
    seen.push(`${r.method()} ${path.replace(/[0-9a-f]{64}/, '<id>')} ${response.status}`);
    return route.fulfill({status: response.status, headers: Object.fromEntries(response.headers),
      body: Buffer.from(await response.arrayBuffer())});
  });
  const page_response = await page.goto(ORIGIN + '/');
  assert.equal(page_response.status(), 200);
  assert.equal(page_response.headers()['x-frame-options'], 'DENY');
  assert(await page.locator('#cleanEmpty').isVisible());
  assert(await page.locator('#cleanLive').isVisible());
  assert(!(await page.locator('#source').isVisible()));
  assert(await page.locator('#save').isDisabled());
  await page.screenshot({path: out + '/clean-portrait.png'});
  await page.setViewportSize({width:800,height:360});
  assert(await page.locator('#cleanLive').isVisible());
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path: out + '/clean-landscape.png'});
  await page.setViewportSize({width:412,height:915});
  await page.locator('#quickThree').evaluate(el=>el.click());
  await page.waitForFunction(() => threeEnabled);
  await page.locator('#cleanLive').click();
  assert.equal(await page.locator('#forgeKaggleServer').inputValue(), ORIGIN + '/');   // same origin, pre-filled
  await page.screenshot({path: out + '/dialog.png'});
  const picture = Buffer.from(await page.evaluate(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 160;
    const g = c.getContext('2d');
    g.fillStyle = '#d0d0d0'; g.fillRect(0, 0, 160, 160);
    g.fillStyle = '#b4502a'; g.fillRect(40, 30, 80, 100);
    return c.toDataURL('image/png').split(',')[1];
  }), 'base64');
  await page.locator('#forgeKaggleImage').setInputFiles({name: 'phone.png', mimeType: 'image/png', buffer: picture});
  // Wrong key first: the Worker answers 401 and the dialog shows its Turkish reason.
  await page.locator('#forgeKaggleAccess').fill('x'.repeat(40));
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(() => $('forgeKaggleStatus').textContent === 'Erişim anahtarı geçersiz');
  // The right key: job created, polled through the Kaggle double, model verified and imported.
  const id = await page.evaluate(async bytes => [...new Uint8Array(await crypto.subtle.digest('SHA-256',
    Uint8Array.from(atob(bytes), c => c.charCodeAt(0))))].map(b => b.toString(16).padStart(2, '0')).join(''),
  picture.toString('base64'));
  k.report = goodReport(id);
  // Item 11: the session also wrote a verified textured GLB (second download).
  const TEXTURED = Buffer.concat([MODEL]);
  k.textured = TEXTURED;
  k.report.mobile.textured = {glb_sha256: crypto.createHash('sha256').update(TEXTURED).digest('hex'), glb_bytes: TEXTURED.length};
  await page.locator('#forgeKaggleImage').setInputFiles({name: 'phone.png', mimeType: 'image/png', buffer: picture});
  await page.locator('#forgeKaggleAccess').fill(TOKEN);
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(n => parts[0]?.type === 'aiMesh' && parts[0].geometry.i.length === n * 3, 58498, {timeout: 60000})
    .catch(async error => { console.error('status:', await page.locator('#forgeKaggleStatus').textContent(), seen); throw error; });
  await page.evaluate(() => { yaw = 0.6; pitch = 0.2; draw(); });
  assert.equal(await page.evaluate(() => three.renderer.info.render.triangles), 58498);
  await page.screenshot({path: out + '/imported.png'});
  await page.locator('#cleanLive').click();
  assert(await page.locator('#forgeKaggleTextured').isVisible(), 'textured download offered');
  const [file] = await Promise.all([page.waitForEvent('download'), page.locator('#forgeKaggleTextured').click()]);
  const texturedBytes = fs.readFileSync(await file.path());
  assert.equal(crypto.createHash('sha256').update(texturedBytes).digest('hex'), k.report.mobile.textured.glb_sha256);
  assert.match(file.suggestedFilename(), /^forge-[0-9a-f]{12}-dokulu\.glb$/);
  const saves = k.calls.filter(c => c === 'SaveKernel').length;
  assert.equal(saves, 1, 'exactly one Kaggle submission');
  assert.equal(k.uploads, 1);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  assert.deepEqual(errors, []);
  const result = {editor_served_by_worker: true, prefilled_origin: true, wrong_key: 401, kaggle_submissions: saves,
    uploads: k.uploads, imported_triangles: 58498, model_bytes: MODEL.length, overflow_px: overflow,
    textured_download: true, requests: seen, compute: 'Kaggle double (no real job)'};
  fs.writeFileSync(out + '/worker-editor.json', JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
