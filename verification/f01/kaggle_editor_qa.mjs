// The HTTP bridge uses a provider double. The editor draws and exports a real GLB.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import fs from 'node:fs';
import {chromium} from 'playwright';
import validator from 'gltf-validator';

const [input, evidence] = process.argv.slice(2);
assert(input && evidence, 'Supply an editor-ready GLB and an evidence directory.');
fs.mkdirSync(evidence, {recursive: true, mode: 0o700});
const raw = fs.readFileSync(input);
const scene = JSON.parse(raw.subarray(20, 20 + raw.readUInt32LE(12)));
const count = scene.accessors[scene.meshes[0].primitives[0].indices].count / 3;
async function validate(data) {
  const {issues} = await validator.validateBytes(data);
  assert.deepEqual([issues.numErrors, issues.numWarnings], [0, 0]);
}
await validate(raw);
const fixture = spawn(process.env.FORGE_QA_PYTHON || 'python', [
  'verification/f01/kaggle_bridge_qa.py', '--serve-fixture', input,
], {stdio: ['ignore', 'pipe', 'inherit']});
let browser;
try {
  const [chunk] = await once(fixture.stdout, 'data');
  const port = Number(String(chunk).trim());
  assert(Number.isInteger(port) && port > 0);
  browser = await chromium.launch({
    executablePath: process.env.FORGE_QA_CHROMIUM,
    args: ['--allow-file-access-from-files', '--enable-unsafe-swiftshader'],
  });
  const context = await browser.newContext({
    viewport: {width: 740, height: 360},
    deviceScaleFactor: 1, hasTouch: true, isMobile: true, acceptDownloads: true,
  });
  const page = await context.newPage();
  const issues = [];
  const calls = [];
  page.on('pageerror', error => issues.push(error.message));
  page.on('requestfailed', request => console.error(request.failure()?.errorText));
  page.on('request', request => {
    if (request.url().startsWith('http:') && !request.url().startsWith('http://127.0.0.1:')) {
      issues.push('Unexpected HTTP request');
    }
    if (request.method() === 'POST') calls.push(new URL(request.url()).pathname);
  });
  page.on('dialog', dialog => dialog.accept());
  await page.addInitScript(() => {
    const original = window.setTimeout;
    window.setTimeout = (callback, timeout, ...args) =>
      original(callback, timeout === 15000 ? 150 : timeout, ...args);
  });
  // Route through the test runner because this workspace's Chromium restricts
  // local sockets. API requests still traverse the real localhost HTTP handler.
  const local = 'http://127.0.0.1:' + port;
  await page.route(local + '/**', async route => {
    const request = route.request();
    if (new URL(request.url()).pathname === '/editor') {
      return route.fulfill({contentType: 'text/html', path: 'Forge_R70_34_Studio.html'});
    }
    const response = await fetch(request.url(), {
      method: request.method(), headers: request.headers(),
      body: request.postDataBuffer() ?? undefined,
    });
    return route.fulfill({
      status: response.status, headers: Object.fromEntries(response.headers),
      body: Buffer.from(await response.arrayBuffer()),
    });
  });
  await page.goto(local + '/editor');
  await page.locator('#quickThree').click();
  await page.waitForFunction(() => threeEnabled);
  await page.locator('#quickAi').click();
  assert(await page.getByRole('button', {name: 'Resimden 3D üret', exact: true}).isVisible());
  await page.locator('#forgeKaggleOpen').click();
  for (const [width, height] of [[667, 375], [740, 360], [800, 360]]) {
    await page.setViewportSize({width, height});
    const fits = await page.locator('#forgeKaggleDialog').evaluate(dialog => {
      const box = dialog.getBoundingClientRect();
      return box.left >= 0 && box.top >= 0 && box.right <= innerWidth &&
        box.bottom <= innerHeight && dialog.scrollWidth <= dialog.clientWidth &&
        dialog.scrollHeight <= dialog.clientHeight &&
        dialog.querySelector('#forgeKaggleStart').getBoundingClientRect().bottom < box.bottom;
    });
    assert(fits, 'Forge Kaggle dialog overflows');
    await page.screenshot({path: evidence + '/dialog-' + width + '.png'});
  }
  // Font metrics differ between machines (a hint line fitted locally and overflowed
  // in CI). Re-check with DejaVu Sans, the widest of the common Linux UI fonts.
  const wide = await page.addStyleTag({content: '#forgeKaggleDialog, #forgeKaggleDialog * {font-family: "DejaVu Sans" !important}'});
  for (const [width, height] of [[667, 375], [740, 360], [800, 360]]) {
    await page.setViewportSize({width, height});
    const fits = await page.locator('#forgeKaggleDialog').evaluate(dialog =>
      dialog.scrollHeight <= dialog.clientHeight && dialog.scrollWidth <= dialog.clientWidth);
    assert(fits, 'Forge Kaggle dialog overflows with a wide font at ' + width + 'x' + height);
  }
  await wide.evaluate(style => style.remove());
  await page.setViewportSize({width: 740, height: 360});
  // F01.01: the server's intake reason reaches the editor (16x16 PNG is too small).
  const tinyImage = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGNkYGhgIAUwkaR6VMOohiGlAQC6nwCgXe7drgAAAABJRU5ErkJggg==', 'base64');
  await page.locator('#forgeKaggleImage').setInputFiles({
    name: 'too-small.png', mimeType: 'image/png', buffer: tinyImage,
  });
  await page.locator('#forgeKaggleServer').fill(local);
  await page.locator('#forgeKaggleAccess').fill('forge-local-test-access-not-a-real-key');
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(() => $('forgeKaggleStatus').textContent === 'Görselin kısa kenarı en az 64 piksel olmalı.');
  assert(await page.locator('#forgeKaggleStart').isEnabled());
  await page.screenshot({path: evidence + '/rejected.png'});
  // A real 128x128 picture (blue square on grey), encoded by the browser.
  const inputImage = Buffer.from(await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 128;
    const context = canvas.getContext('2d');
    context.fillStyle = '#c8c8c8';
    context.fillRect(0, 0, 128, 128);
    context.fillStyle = '#1e50c8';
    context.fillRect(32, 32, 64, 64);
    return canvas.toDataURL('image/png').split(',')[1];
  }), 'base64');
  await page.locator('#forgeKaggleImage').setInputFiles({
    name: 'local-fixture.png', mimeType: 'image/png', buffer: inputImage,
  });
  await page.locator('#forgeKaggleAccess').fill('forge-local-test-access-not-a-real-key');
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(() => $('forgeKaggleStatus').textContent.includes('GPU kuyruğunda'), null, {timeout: 8000})
    .catch(async error => {
      console.error('Editor status:', await page.locator('#forgeKaggleStatus').textContent());
      throw error;
    });
  await page.screenshot({path: evidence + '/queued.png'});
  await page.waitForFunction(() => $('forgeKaggleStatus').textContent.includes('modeli üretiyor'));
  await page.waitForFunction(n => parts[0]?.type === 'aiMesh' && parts[0].geometry.i.length === n * 3, count);
  // F01.04 scale and centre: the editor normalises every model the same way (longest side 2, box centred).
  const box = await page.evaluate(() => {
    const v = parts[0].geometry.v, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < v.length; i++) { lo[i % 3] = Math.min(lo[i % 3], v[i]); hi[i % 3] = Math.max(hi[i % 3], v[i]); }
    return {size: Math.max(...hi.map((x, k) => x - lo[k])), centre: hi.map((x, k) => (x + lo[k]) / 2)};
  });
  assert(Math.abs(box.size - 2) < 1e-4, 'model is not normalised to size 2: ' + box.size);
  assert(box.centre.every(c => Math.abs(c) < 1e-4), 'model is not centred: ' + box.centre);
  for (const [angle, radians] of Object.entries({
    front: 0, back: Math.PI, right: Math.PI / 2, left: -Math.PI / 2, diagonal: Math.PI / 4,
  })) {
    await page.evaluate(radians => {yaw = radians; pitch = .08; draw();}, radians);
    assert.equal(await page.evaluate(() => three.renderer.info.render.triangles), count);
    await page.screenshot({path: evidence + '/' + angle + '.png'});
  }
  // F01.07: the user turns the model a full 360 degrees by dragging (mouse and finger).
  const grid = () => page.evaluate(() => {
    draw();                                              // read the frame in the same task it was drawn
    const small = document.createElement('canvas');
    small.width = small.height = 32;
    const context = small.getContext('2d');
    context.drawImage(three.renderer.domElement, 0, 0, 32, 32);
    return Array.from(context.getImageData(0, 0, 32, 32).data.filter((_, i) => i % 4 === 0));
  });
  const difference = (a, b) => a.reduce((sum, x, i) => sum + Math.abs(x - b[i]), 0) / a.length;
  const view = await page.locator('#view').boundingBox();
  const cx = view.x + view.width / 2, cy = view.y + view.height / 2;
  await page.evaluate(() => {yaw = 0; pitch = .08; draw();});
  const start = await grid();
  const step = (Math.PI / 4) / .012;                       // pixels for 45 degrees (editor: 0.012 rad per px)
  let previous = start;
  for (let k = 1; k <= 8; k++) {
    const before = await page.evaluate(() => yaw);
    await page.mouse.move(cx - step / 2, cy);
    await page.mouse.down();
    await page.mouse.move(cx + step / 2, cy, {steps: 6});
    await page.mouse.up();
    const turned = await page.evaluate(() => yaw) - before;
    assert(Math.abs(turned - Math.PI / 4) < 1e-6, 'drag did not turn 45 degrees: ' + turned);
    assert.equal(await page.evaluate(() => three.renderer.info.render.triangles), count);
    const now = await grid();
    if (k < 8) assert(difference(now, previous) > 0.5, 'view did not change after a 45 degree drag');
    previous = now;
    await page.screenshot({path: evidence + '/drag-' + (45 * k) + '.png'});
  }
  assert(difference(previous, start) < 0.5, 'a full 360 degree drag does not return to the start view');
  // Finger drag: real touch events; the model turns and the page does not scroll.
  const cdp = await context.newCDPSession(page);
  const yawBefore = await page.evaluate(() => yaw);
  const touch = (type, x) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: type === 'touchEnd' ? [] : [{x, y: cy}]});
  await touch('touchStart', cx - 50);
  for (let x = cx - 40; x <= cx + 50; x += 10) await touch('touchMove', x);
  await touch('touchEnd');
  const fingerTurn = await page.evaluate(() => yaw) - yawBefore;
  assert(Math.abs(fingerTurn - 100 * .012) < 1e-6, 'finger drag did not turn the model: ' + fingerTurn);
  assert.equal(await page.evaluate(() => scrollX + scrollY), 0);
  // A long vertical drag never flips the model over (pitch is clamped).
  await page.mouse.move(cx, cy - 100);
  await page.mouse.down();
  await page.mouse.move(cx, cy + 150, {steps: 5});
  await page.mouse.up();
  assert(await page.evaluate(() => Math.abs(pitch) <= 1.45));
  await page.getByRole('button', {name: 'Düzenle', exact: true}).click();
  const translateX = page.locator('#edit label').filter({hasText: /^X$/}).first().locator('input');
  await translateX.fill('0.15');
  await translateX.press('Tab');
  assert.equal(await page.evaluate(() => parts[0].t[0]), 0.15);
  await page.screenshot({path: evidence + '/edited.png'});
  await page.getByRole('button', {name: 'Düzenle', exact: true}).click();
  const download = page.waitForEvent('download');
  await page.locator('#save').click();
  const exported = evidence + '/roundtrip.glb';
  await (await download).saveAs(exported);
  await validate(fs.readFileSync(exported));
  assert.deepEqual(calls, ['/v1/kaggle-jobs', '/v1/kaggle-jobs']);   // rejected, then accepted
  assert.deepEqual(issues, []);
  console.log(JSON.stringify({provider: 'local test double', rejectedTooSmall: true, renderedTriangles: count,
    angles: 5, dragTurns360: 8, fingerDrag: true, dialogSizes: 3, normalisedSize: 2, centred: true, translationEdited: true, KhronosErrors: 0, KhronosWarnings: 0, jsErrors: issues.length}));
} finally {
  await browser?.close();
  fixture.kill();
}
