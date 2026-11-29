// Usage: node live_editor_check.mjs OUT_DIR  (needs playwright; uses no access key)
// Live check of the deployed editor on the Worker (no access key used): phone viewport,
// page load, AI dialog, server field pre-filled with the Worker origin, wrong key -> Worker 401 text.
import {chromium} from 'playwright';
const SITE = 'https://forge-f01-proxy.forge-8ebdafe353b8.workers.dev/';
const out = process.argv[2];
const browser = await chromium.launch({args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']});
const context = await browser.newContext({viewport: {width: 412, height: 915}, isMobile: true, hasTouch: true,
  userAgent: 'Mozilla/5.0 (Linux; Android 15; RMX3710) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Mobile Safari/537.36'});
const page = await context.newPage();
const errors = [], calls = [];
page.on('pageerror', e => errors.push(e.message));
page.on('dialog', d => d.accept());
page.on('response', r => { if (r.url().includes('/v1/')) calls.push(`${r.request().method()} ${new URL(r.url()).pathname} ${r.status()}`); });
const started = Date.now();
const response = await page.goto(SITE, {waitUntil: 'load', timeout: 60000});
const loadMs = Date.now() - started;
await page.locator('#quickThree').click();
await page.waitForFunction(() => typeof threeEnabled !== "undefined" && threeEnabled);
await page.locator('#quickAi').click();
await page.locator('#forgeKaggleOpen').click();
const server = await page.locator('#forgeKaggleServer').inputValue();
const png = Buffer.from(await page.evaluate(() => { const c = document.createElement('canvas'); c.width = c.height = 160;
  const g = c.getContext('2d'); g.fillStyle = '#ccc'; g.fillRect(0, 0, 160, 160); g.fillStyle = '#a33'; g.fillRect(40, 30, 80, 100);
  return c.toDataURL('image/png').split(',')[1]; }), 'base64');
await page.locator('#forgeKaggleImage').setInputFiles({name: 'phone.png', mimeType: 'image/png', buffer: png});
await page.locator('#forgeKaggleAccess').fill('wrong-key-' + 'x'.repeat(40));
await page.locator('#forgeKaggleStart').click();
await page.waitForFunction(() => /anahtar/i.test(document.getElementById('forgeKaggleStatus').textContent), null, {timeout: 30000});
const status = await page.locator('#forgeKaggleStatus').textContent();
await page.screenshot({path: out + '/live-dialog.png'});
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
console.log(JSON.stringify({http: response.status(), headers: {xfo: response.headers()['x-frame-options'], nosniff: response.headers()['x-content-type-options']},
  load_ms: loadMs, server_prefilled: server, wrong_key_status_text: status, api_calls: calls, overflow_px: overflow, js_errors: errors}));
await browser.close();
