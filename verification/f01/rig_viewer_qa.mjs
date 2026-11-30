// Items 15-21: a rigged Forge GLB opens in the editor's animation viewer ("Animasyonlu GLB aç"),
// lists its five clips, every clip really moves the model on screen, and "GLB indir" hands back the
// same bytes (skin and animations intact, Khronos 0 errors / 0 warnings).
// Usage: node rig_viewer_qa.mjs EDITOR_HTML RIGGED_GLB OUT_DIR
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {chromium} from 'playwright';
import validator from 'gltf-validator';

const [editor, input, out] = process.argv.slice(2);
assert(editor && input && out, 'usage: rig_viewer_qa.mjs EDITOR_HTML RIGGED_GLB OUT_DIR');
fs.mkdirSync(out, {recursive: true});
const raw = fs.readFileSync(input);
const {issues, info} = await validator.validateBytes(new Uint8Array(raw));
assert.deepEqual([issues.numErrors, issues.numWarnings], [0, 0], 'Khronos');
assert.equal(info.animationCount, 5);
assert.equal(info.skinCount ?? 1, 1);

const browser = await chromium.launch({
  executablePath: process.env.FORGE_QA_CHROMIUM,
  args: ['--allow-file-access-from-files', '--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader'],
});
const report = {clips: {}};
try {
  const context = await browser.newContext({viewport: {width: 740, height: 360}, deviceScaleFactor: 1,
    hasTouch: true, isMobile: true, acceptDownloads: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://' + path.resolve(editor));
  await page.waitForFunction(() => customElements.get('model-viewer'), null, {timeout: 60000});
  await page.locator('#rigFile').setInputFiles(input);
  const viewer = page.locator('#animatedModel');
  await page.waitForFunction(() => document.getElementById('rigDialog').open
    && document.getElementById('rigClip').options.length > 0, null, {timeout: 120000});
  const clips = await page.evaluate(() => [...document.getElementById('rigClip').options].map(o => o.value));
  assert.deepEqual(clips, ['idle', 'walk', 'attack', 'hurt', 'death']);
  // model-viewer 4.1.0 fires load before its progress bar fades: opacity 0.3s after 1s.
  // Wait for the actual overlay to disappear, not a fixed sleep or a relaxed pixel threshold.
  await page.waitForFunction(() => {
    const v = document.getElementById('animatedModel');
    const bar = v.shadowRoot?.querySelector('#default-progress-bar > .bar');
    return v.loaded && v.modelIsVisible && bar && Number(getComputedStyle(bar).opacity) === 0;
  }, null, {timeout: 15000});
  report.progressOverlayHidden = true;
  report.status = await page.locator('#rigStatus').textContent();
  assert.equal(report.status, '');
  for (const clip of clips) {
    await page.selectOption('#rigClip', clip);
    const shots = [];
    // Start, start again (screen noise), and the clip's peak.
    const peak = {idle: 0.25, walk: 0.25, attack: 0.5, hurt: 0.5, death: 0.99}[clip];
    for (const fraction of [0, 0, peak]) {
      await page.evaluate(([name, f]) => {
        const v = document.getElementById('animatedModel');
        v.animationName = name; v.pause();
        v.currentTime = f * v.duration;
      }, [clip, fraction]);
      await page.waitForTimeout(400);
      const file = path.join(out, `${clip}-${shots.length === 0 ? 'start' : shots.length === 1 ? 'start2' : 'peak'}.png`);
      shots.push(await viewer.screenshot({path: file}));
    }
    const duration = await page.evaluate(() => document.getElementById('animatedModel').duration);
    // Count pixels that differ between the start and the middle of the clip.
    const diff = pair => page.evaluate(async ([a, b]) => {
      const load = src => new Promise(r => { const i = new Image(); i.onload = () => r(i); i.src = src; });
      const [x, y] = await Promise.all([load(a), load(b)]);
      const c = document.createElement('canvas'); c.width = x.width; c.height = x.height;
      const g = c.getContext('2d');
      g.drawImage(x, 0, 0); const p = g.getImageData(0, 0, c.width, c.height).data;
      g.drawImage(y, 0, 0); const q = g.getImageData(0, 0, c.width, c.height).data;
      let n = 0, lit = 0;
      for (let i = 0; i < p.length; i += 4) {
        if (Math.abs(p[i] - q[i]) + Math.abs(p[i + 1] - q[i + 1]) + Math.abs(p[i + 2] - q[i + 2]) > 30) n++;
        if (p[i] + p[i + 1] + p[i + 2] > 120) lit++;
      }
      return {changed: n / (p.length / 4), lit: lit / (p.length / 4)};
    }, pair.map(s => 'data:image/png;base64,' + s.toString('base64')));
    const noise = (await diff([shots[0], shots[1]])).changed;
    const changed = await diff([shots[0], shots[2]]);
    report.clips[clip] = {duration, noise, ...changed};
    assert(changed.changed > Math.max(0.002, 3 * noise), clip + ': clip does not move the model beyond screen noise');
    assert(duration > 0.3, clip + ' duration');
    assert(changed.lit > 0.01, clip + ': model not drawn');
  }
  const download = await page.locator('#saveRig').getAttribute('href');
  const bytes = await page.evaluate(async url => [...new Uint8Array(await (await fetch(url)).arrayBuffer())], download);
  report.download_identical = Buffer.from(bytes).equals(raw);
  assert(report.download_identical, 'GLB indir must return the rigged bytes');
  report.page_errors = errors;
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
fs.writeFileSync(path.join(out, 'rig-viewer.json'), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report));
