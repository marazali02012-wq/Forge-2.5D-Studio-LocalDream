// Tests for the Cloudflare Worker proxy (studio/cloud-ai/worker/forge_worker.mjs)
// against an in-memory KV and a stateful local Kaggle double. No network, no
// Kaggle account, no Cloudflare account. The served model is a real mobile GLB.
// Usage: node worker_qa.mjs
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import zlib from 'node:zlib';
import worker, {ForgeCoordinator} from '../../studio/cloud-ai/worker/forge_worker.mjs';

import {here, MODEL, realPng, PNG, sha, TOKEN, KV, kaggleDouble, goodReport} from './worker_doubles.mjs';

function environment() {
  return {JOBS: new KV(), KAGGLE_OWNER: 'fixture', KAGGLE_API_TOKEN: 'KGAT_test-token', FORGE_ACCESS_TOKEN: TOKEN,
    ALLOWED_ORIGINS: 'https://forge.example', MAX_ACTIVE: '3', MAX_NEW_PER_DAY: '10', CLAIM_WAIT_MS: '20'};
}

const call = (env, k, method, pathname, {body, token = TOKEN, origin = 'https://forge.example', type = 'application/octet-stream',
  scheme = 'https', headers = {}} = {}) =>
  worker.fetch(new Request(scheme + '://worker.example' + pathname, {
    method, body, headers: {...(token ? {Authorization: 'Bearer ' + token} : {}), ...(origin ? {Origin: origin} : {}),
      ...(body ? {'Content-Type': type} : {}), ...headers}}), env, {}, k.fetch);

const results = [];
async function test(name, fn) {
  await fn();
  results.push(name);
  console.log('ok -', name);
}

await test('access key, origin, type and size are enforced', async () => {
  const env = environment(), k = kaggleDouble();
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: PNG, token: ''})).status, 401);
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: PNG, token: 'x'.repeat(40)})).status, 401);
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: PNG, origin: 'https://evil.example'})).status, 403);
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: Buffer.from('not an image at all')})).status, 415);
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: Buffer.concat([PNG, Buffer.alloc(5 * 1024 * 1024)])})).status, 413);
  assert.deepEqual(k.calls, []);
});

// Real files encoded by Pillow; the expected answer is forge_image.inspect's own
// decision. The Worker reads only headers, so the decode-only reasons (truncated,
// fully transparent, single colour) are left to forge_image.py in the session.
const FIXTURES = String.raw`
import io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
root, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(root / "studio/cloud-ai"))
import forge_image
def scene(w, h):
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.full((h, w, 3), 200, np.uint8)
    rgb[h // 4: 3 * h // 4, w // 8: w // 2] = [30, 80, 200]
    rgb[(xx - 3 * w // 4) ** 2 + (yy - h // 2) ** 2 < (h // 5) ** 2] = [240, 140, 20]
    return Image.fromarray(rgb)
def enc(image, fmt, **kw):
    b = io.BytesIO(); image.save(b, format=fmt, **kw); return b.getvalue()
s = scene(256, 192)
exif = Image.Exif(); exif[0x0112] = 6
rgba = np.zeros((256, 256, 4), np.uint8); rgba[64:192, 64:192] = [40, 120, 200, 255]
flip = s.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
noise = Image.fromarray(np.random.default_rng(1).integers(0, 255, (1400, 1400, 3), np.uint8))
cases = {
    "ok.png": (enc(s, "PNG"), "image/png"),
    "ok.jpg": (enc(s, "JPEG", quality=90), "image/jpeg"),
    "ok-progressive.jpg": (enc(s, "JPEG", quality=90, progressive=True), "image/jpeg"),
    "ok-exif.jpg": (enc(scene(240, 120), "JPEG", quality=90, exif=exif.tobytes()), "image/jpeg"),
    "ok-lossy.webp": (enc(s, "WEBP", quality=80), "image/webp"),
    "ok-lossless.webp": (enc(s, "WEBP", lossless=True), "image/webp"),
    "ok-alpha.webp": (enc(Image.fromarray(rgba), "WEBP", quality=80), "image/webp"),
    "octet-stream.png": (enc(s, "PNG"), "application/octet-stream"),
    "small.png": (enc(scene(20, 20), "PNG"), "image/png"),
    "thin.jpg": (enc(scene(40, 300), "JPEG", quality=90), "image/jpeg"),
    "thin.webp": (enc(scene(300, 40), "WEBP", lossless=True), "image/webp"),
    "apng.png": (enc(s, "PNG", save_all=True, append_images=[flip]), "image/png"),
    "animated.webp": (enc(s, "WEBP", save_all=True, append_images=[flip], lossless=True), "image/webp"),
    "big.png": (enc(Image.new("RGB", (4000, 3100)), "PNG"), "image/png"),
    "png-as-jpeg.png": (enc(s, "PNG"), "image/jpeg"),
    "over-5mib.png": (enc(noise, "PNG"), "image/png"),
    "truncated.jpg": (enc(noise.resize((512, 512)), "JPEG", quality=90)[:6000], "image/jpeg"),
    "transparent.png": (enc(Image.new("RGBA", (256, 256), (255, 0, 0, 0)), "PNG"), "image/png"),
    "blank.png": (enc(Image.new("RGB", (256, 256), (128, 128, 128)), "PNG"), "image/png"),
}
rows = []
for name, (raw, media) in cases.items():
    (out / name).write_bytes(raw)
    try:
        forge_image.inspect(raw, media if media.startswith("image/") else None); code = None
    except forge_image.ImageRejected as e:
        code = e.code
    rows.append({"file": name, "type": media, "code": code})
print(json.dumps(rows))
`;

await test('intake: header checks agree with forge_image.py on real PNG, JPEG and WebP files', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'forge-intake-'));
  try {
    const rows = JSON.parse(execFileSync('python3', ['-c', FIXTURES, path.resolve(here, '../..'), dir],
      {maxBuffer: 1 << 20}).toString());
    const deferred = new Set(['corrupt', 'transparent', 'blank']);
    const seen = {};
    for (const row of rows) {
      const env = environment(), k = kaggleDouble();
      const response = await call(env, k, 'POST', '/v1/jobs', {body: fs.readFileSync(path.join(dir, row.file)), type: row.type});
      const body = await response.json();
      const expected = row.code && !deferred.has(row.code) ? row.code : null;
      assert.equal(body.code ?? null, expected, row.file + ': ' + JSON.stringify(body));
      if (expected) {
        assert.equal(response.status, expected === 'size' ? 413 : 400, row.file);
        assert.ok(body.error.length > 10, row.file);
        assert.deepEqual(k.calls, [], row.file);            // refused before any Kaggle call
      } else {
        assert.equal(response.status, 202, row.file);
      }
      seen[row.file] = row.code ?? 'accepted';
    }
    assert.equal(Object.keys(seen).length, 19);
    assert.deepEqual(Object.values(seen).filter(c => c === 'accepted').length, 8);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
});

await test('paid scaling reported or quota unreadable: no job, nothing written', async () => {
  for (const quota of [{gpuQuota: {isPayToScaleEnabled: true}}, {tpuQuota: {isPayToScaleEnabled: null}}, 'fail']) {
    const env = environment(), k = kaggleDouble({quota});
    const response = await call(env, k, 'POST', '/v1/jobs', {body: PNG});
    assert.equal(response.status, 503);
    assert.equal(env.JOBS.map.size, 0);
    assert.deepEqual(k.calls, ['GetAcceleratorQuotaStatistics']);
  }
});

await test('full lifecycle: one Kaggle CPU job per image, verified mobile GLB served', async () => {
  const env = environment(), k = kaggleDouble();
  const first = await call(env, k, 'POST', '/v1/jobs', {body: PNG});
  assert.equal(first.status, 202);
  const job = await first.json();
  assert.equal(job.id, sha(PNG));
  assert.equal(job.state, 'dataset');
  const again = await call(env, k, 'POST', '/v1/jobs', {body: PNG});
  assert.equal(again.status, 200);
  assert.equal((await again.json()).id, job.id);
  assert.equal(k.uploads, 1);
  assert.equal(k.calls.filter(c => c === 'StartBlobUpload').length, 1);
  k.report = goodReport(job.id);
  const states = [];
  for (let i = 0; i < 6; i++) states.push((await (await call(env, k, 'GET', '/v1/jobs/' + job.id)).json()).state);
  assert.deepEqual(states, ['submitted', 'submitted', 'running', 'verifying', 'ready', 'ready']);
  assert.equal(k.kernels.size, 1);
  const saved = [...k.kernels.values()][0];
  assert.equal(saved.enableGpu, false);
  assert.equal(saved.enableTpu, false);
  assert.equal(saved.isPrivate, true);
  assert.equal(saved.sessionTimeoutSeconds, 9 * 3600);
  assert.deepEqual(saved.datasetDataSources, ['fixture/forge-f01-input-' + job.id.slice(0, 32)]);
  // The submitted notebook is valid Python and ships byte-identical sources.
  const script = path.join(here, '.worker-kernel-check.py');
  fs.writeFileSync(script, saved.text.split('"""F01 private Kaggle CPU session', 1)[0]
    + '\nimport json, pathlib\nroot = pathlib.Path(' + JSON.stringify(path.resolve(here, '../..')) + ')\n'
    + 'paths = {"forge_image.py": "studio/cloud-ai", "forge_mask.py": "studio/cloud-ai", "forge_orient.py": "studio/cloud-ai", "forge_color.py": "studio/cloud-ai", "forge_texture.py": "studio/cloud-ai", "triposg_cpu.py": "studio/cloud-ai"}\n'
    + 'for n, src in FORGE_FILES.items():\n    assert (root / paths.get(n, "verification/f01") / n).read_text() == src, n\n'
    + 'assert FORGE_JOB_ID == FORGE_IMAGE_SHA256 and FORGE_BF16 is False\nprint(len(FORGE_FILES))\n');
  try {
    assert.equal(execFileSync('python3', [script]).toString().trim(), '10');
    execFileSync('python3', ['-c', 'import sys; compile(open(sys.argv[1]).read(), "k", "exec")', script]);
  } finally { fs.rmSync(script, {force: true}); }
  const download = await call(env, k, 'GET', `/v1/jobs/${job.id}/model`);
  assert.equal(download.status, 200);
  assert.equal(download.headers.get('content-type'), 'model/gltf-binary');
  assert.equal(sha(Buffer.from(await download.arrayBuffer())), sha(MODEL));
  assert.deepEqual(JSON.parse(await env.JOBS.get('active')), []);
});

await test('item 11: the verified textured GLB is a second download; a bad one never blocks the model', async () => {
  for (const variant of ['good', 'tampered', 'absent']) {
    const env = environment(), k = kaggleDouble();
    const job = await (await call(env, k, 'POST', '/v1/jobs', {body: PNG})).json();
    k.report = goodReport(job.id);
    const TEXTURED = Buffer.concat([MODEL, Buffer.alloc(0)]);
    if (variant !== 'absent') {
      k.textured = TEXTURED;
      k.report.mobile.textured = {glb_sha256: variant === 'good' ? sha(TEXTURED) : '0'.repeat(64), glb_bytes: TEXTURED.length};
    }
    let last;
    for (let i = 0; i < 6; i++) last = await (await call(env, k, 'GET', '/v1/jobs/' + job.id)).json();
    assert.equal(last.state, 'ready', variant);
    assert.equal((await call(env, k, 'GET', `/v1/jobs/${job.id}/model`)).status, 200, variant);
    const textured = await call(env, k, 'GET', `/v1/jobs/${job.id}/textured`);
    const editor = await (await call(env, k, 'GET', '/v1/kaggle-jobs/' + job.id)).json();
    if (variant === 'good') {
      assert.equal(textured.status, 200);
      assert.equal(textured.headers.get('content-type'), 'model/gltf-binary');
      assert.equal(sha(Buffer.from(await textured.arrayBuffer())), sha(TEXTURED));
      assert.equal(editor.textured, true);
    } else {
      assert.equal(textured.status, 404, variant);
      assert.equal(editor.textured, undefined, variant);
    }
  }
});

await test('tampered or misplaced output is never served', async () => {
  for (const variant of ['hash', 'job', 'host']) {
    const env = environment(), k = kaggleDouble({statusSeq: [{status: 2}]});
    const id = (await (await call(env, k, 'POST', '/v1/jobs', {body: PNG})).json()).id;
    await call(env, k, 'GET', '/v1/jobs/' + id);                // submit
    await call(env, k, 'GET', '/v1/jobs/' + id);                // complete -> verifying
    k.report = goodReport(variant === 'job' ? 'f'.repeat(64) : id);
    if (variant === 'hash') k.model = Buffer.concat([MODEL.subarray(0, MODEL.length - 4), Buffer.from('evil')]);
    if (variant === 'host') k.outputHost = 'attacker.example';
    const response = await call(env, k, 'GET', '/v1/jobs/' + id);
    assert.equal(response.status, 502, variant);
    assert.equal((await call(env, k, 'GET', `/v1/jobs/${id}/model`)).status, 409, variant);
  }
});

await test('a session whose mobile gate failed is reported, not delivered', async () => {
  const env = environment(), k = kaggleDouble({statusSeq: [{status: 2}]});
  const id = (await (await call(env, k, 'POST', '/v1/jobs', {body: PNG})).json()).id;
  await call(env, k, 'GET', '/v1/jobs/' + id);
  await call(env, k, 'GET', '/v1/jobs/' + id);
  k.report = {...goodReport(id), mobile: {gate_passed: false, gates: {surface: false}}};
  const view = await (await call(env, k, 'GET', '/v1/jobs/' + id)).json();
  assert.equal(view.state, 'rejected');
  assert.equal((await call(env, k, 'GET', `/v1/jobs/${id}/model`)).status, 409);
});

await test('an interrupted submission is reconciled, never submitted twice', async () => {
  const env = environment(), k = kaggleDouble();
  const id = (await (await call(env, k, 'POST', '/v1/jobs', {body: PNG})).json()).id;
  const job = JSON.parse(env.JOBS.map.get('job:' + id));
  job.state = 'submitting';                                       // crashed after SaveKernel was sent
  env.JOBS.map.set('job:' + id, JSON.stringify(job));
  k.kernels.set('fixture/' + job.slug, {});                       // ...and Kaggle did receive it
  const view = await (await call(env, k, 'GET', '/v1/jobs/' + id)).json();
  assert.equal(view.state, 'submitted');
  assert.equal(k.calls.filter(c => c === 'SaveKernel').length, 0);
});

await test('HTTPS only: a plain-HTTP request is refused before the key is even read', async () => {
  // workers.dev answers on http:// too; a client using it would send the key in clear text.
  const env = environment(), k = kaggleDouble();
  const response = await call(env, k, 'GET', '/v1/jobs/' + '0'.repeat(64), {scheme: 'http'});
  assert.equal(response.status, 403);
  assert.match((await response.json()).error, /HTTPS/);
  assert.deepEqual(k.calls, []);
});

await test('a server key that HTTP cannot carry (non-ASCII, short) fails closed with 503', async () => {
  // Root cause of the first live deployment: the key held a Turkish letter, which no browser or
  // HTTP client can send in a header, so every request was 401 and nothing showed why.
  for (const bad of ['gizli-anahtar-ğüşıöç-0123456789abcdefghij', 'short-key']) {
    const env = {...environment(), FORGE_ACCESS_TOKEN: bad}, k = kaggleDouble();
    const response = await call(env, k, 'GET', '/v1/jobs/' + '0'.repeat(64), {token: 'x'.repeat(40)});
    assert.equal(response.status, 503, bad);
    assert.deepEqual(k.calls, []);
  }
});

await test('health: authenticated, read-only check of KV, Kaggle access and the paid-scaling guard', async () => {
  const env = environment(), k = kaggleDouble();
  assert.equal((await call(env, k, 'GET', '/v1/health', {token: ''})).status, 401);
  const view = await (await call(env, k, 'GET', '/v1/health')).json();
  assert.deepEqual(view.kaggle, {reachable: true, paid_scaling_off: true, cpu_admitted: true});
  assert.equal(view.kv, true);
  assert.equal(view.compute_enabled, true);
  assert.deepEqual(view.limits, {max_active: 3, max_new_per_day: 10, active: 0, today: 0});
  assert.deepEqual(k.calls, ['GetAcceleratorQuotaStatistics']);     // nothing created, nothing started
  assert.equal(env.JOBS.map.size, 0);                                 // nothing written
  const paid = kaggleDouble({quota: {gpuQuota: {isPayToScaleEnabled: true}}});
  const closed = await (await call({...env, MAX_NEW_PER_DAY: '0'}, paid, 'GET', '/v1/health')).json();
  assert.deepEqual(closed.kaggle, {reachable: true, paid_scaling_off: false, cpu_admitted: false});
  assert.equal(closed.compute_enabled, false);
});

await test('daily limit 0 refuses a valid image without any Kaggle call', async () => {
  const env = {...environment(), MAX_NEW_PER_DAY: '0'}, k = kaggleDouble();
  const response = await call(env, k, 'POST', '/v1/jobs', {body: PNG});
  assert.equal(response.status, 429);
  assert.deepEqual(k.calls, []);
});

await test('concurrent requests: one image is uploaded and submitted to Kaggle once', async () => {
  // KV has no transactions; without a claim two simultaneous requests both passed the checks.
  const env = environment(), k = kaggleDouble({saveDelay: 30});
  const posts = await Promise.all([1, 2, 3].map(() => call(env, k, 'POST', '/v1/jobs', {body: PNG})));
  const statuses = posts.map(r => r.status);
  assert.equal(statuses.filter(s => s === 202).length, 1, JSON.stringify(statuses));   // one creates the job
  assert.ok(statuses.every(s => [200, 202, 409].includes(s)), JSON.stringify(statuses)); // others: same job or retry
  assert.equal(k.uploads, 1);
  assert.equal(Number(await env.JOBS.get('day:' + new Date().toISOString().slice(0, 10))), 1);
  const id = sha(PNG);
  await Promise.all([1, 2, 3].map(() => call(env, k, 'GET', '/v1/jobs/' + id)));
  assert.equal(k.calls.filter(c => c === 'SaveKernel').length, 1);
  assert.deepEqual(JSON.parse(await env.JOBS.get('active')), [id]);
});

await test('concurrent requests for different images cannot exceed the active limit', async () => {
  const env = {...environment(), MAX_ACTIVE: '1'}, k = kaggleDouble();
  const images = [realPng(128, 128), realPng(130, 128), realPng(132, 128)];
  const statuses = (await Promise.all(images.map(body => call(env, k, 'POST', '/v1/jobs', {body})))).map(r => r.status);
  assert.equal(statuses.filter(s => s === 202).length, 1, JSON.stringify(statuses));
  assert.equal(JSON.parse(await env.JOBS.get('active')).length, 1);
});

await test('static queue and actual CPU session are distinct, including provider requeue', async () => {
  const env=environment(), k=kaggleDouble({statusSeq:[{}, {status:1}, {status:'NEW_SCRIPT'}, {status:0}, {status:1}, {status:2}]});
  const first=await call(env,k,'POST','/v1/kaggle-jobs',{body:PNG,type:'image/png'});
  const {id}=await first.json(); k.report=goodReport(id);
  const entries=[];
  for(let i=0;i<9;i++) entries.push(await (await call(env,k,'GET','/v1/kaggle-jobs/'+id)).json());
  assert.deepEqual(entries.map(x=>x.status),['submitted','submitted','running','submitted','submitted','running','verifying','ready','ready']);
  assert.match(entries[1].message,/bekleniyor/);
  assert.match(entries[2].message,/oturumu çalışıyor/);
  assert.equal(k.calls.filter(x=>x==='SaveKernel').length,1);
});

await test('editor protocol: /v1/kaggle-jobs speaks the R70.34 dialog format (id, status, message)', async () => {
  // kaggle_jobs.js polls {id, status, message} until status is ready, error, cancelled or timed_out,
  // then downloads /model and checks Content-Type and Content-Length (<= 8 MB).
  const env = environment(), k = kaggleDouble();
  const created = await call(env, k, 'POST', '/v1/kaggle-jobs', {body: PNG, type: 'image/png'});
  assert.equal(created.status, 202);
  const job = await created.json();
  assert.deepEqual(Object.keys(job).sort(), ['id', 'message', 'status']);
  assert.equal(job.id, sha(PNG));
  k.report = goodReport(job.id);
  const seen = [];
  for (let i = 0; i < 6; i++) seen.push((await (await call(env, k, 'GET', '/v1/kaggle-jobs/' + job.id)).json()).status);
  assert.deepEqual(seen, ['submitted', 'submitted', 'running', 'verifying', 'ready', 'ready']);
  const model = await call(env, k, 'GET', `/v1/kaggle-jobs/${job.id}/model`);
  assert.equal(model.headers.get('content-type'), 'model/gltf-binary');
  assert.equal(Number(model.headers.get('content-length')), MODEL.length);
  assert.equal(sha(Buffer.from(await model.arrayBuffer())), sha(MODEL));
  // A refused (rejected) session is terminal for the editor: "error", never polled forever.
  const env2 = environment(), k2 = kaggleDouble({statusSeq: [{status: 2}]});
  const id2 = (await (await call(env2, k2, 'POST', '/v1/kaggle-jobs', {body: PNG})).json()).id;
  await call(env2, k2, 'GET', '/v1/kaggle-jobs/' + id2);
  await call(env2, k2, 'GET', '/v1/kaggle-jobs/' + id2);
  k2.report = {...goodReport(id2), mobile: {gate_passed: false, gates: {surface: false}}};
  assert.equal((await (await call(env2, k2, 'GET', '/v1/kaggle-jobs/' + id2)).json()).status, 'error');
});

await test('the editor served by the Worker itself: page without a key, API same-origin with the key', async () => {
  const env = environment(), k = kaggleDouble();
  assert.equal((await call(env, k, 'GET', '/', {token: '', origin: ''})).status, 404);     // not uploaded yet
  await env.JOBS.put('site:editor', '<!doctype html><title>Forge</title>');
  const page = await call(env, k, 'GET', '/', {token: '', origin: ''});
  assert.equal(page.status, 200);
  assert.match(page.headers.get('content-type'), /^text\/html/);
  assert.equal(page.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(page.headers.get('x-frame-options'), 'DENY');
  assert.equal(await page.text(), '<!doctype html><title>Forge</title>');
  // The page's own origin may call the API (browsers send Origin on POST); others still may not.
  const same = await call(env, k, 'POST', '/v1/kaggle-jobs', {body: PNG, origin: 'https://worker.example'});
  assert.equal(same.status, 202);
  assert.equal(same.headers.get('access-control-allow-origin'), 'https://worker.example');
  assert.equal((await call(env, k, 'POST', '/v1/kaggle-jobs', {body: PNG, origin: 'https://evil.example'})).status, 403);
  assert.equal((await call(env, k, 'POST', '/v1/kaggle-jobs', {body: PNG, origin: 'https://worker.example', token: ''})).status, 401);
  assert.equal((await call(env, k, 'GET', '/', {token: '', origin: '', scheme: 'http'})).status, 403);
});

console.log(JSON.stringify({worker_tests: results.length}));

await test('legacy credentials: Basic auth only, health read-only, zero compute', async () => {
  const env = {...environment(), KAGGLE_JSON: JSON.stringify({username: 'fixture', key: 'fake-legacy-key'}), MAX_NEW_PER_DAY: '0'};
  const k = kaggleDouble({authorization: 'Basic ' + Buffer.from('fixture:fake-legacy-key').toString('base64')});
  const response = await call(env, k, 'GET', '/v1/health');
  assert.equal(response.status, 200);
  const result = await response.json();
  assert.equal(result.kaggle.reachable, true);
  assert.equal(result.compute_enabled, false);
  assert.equal((await call(env,k,'POST','/v1/jobs',{body:PNG})).status,429);
  assert.deepEqual(k.calls,['GetAcceleratorQuotaStatistics']);
  assert.equal((await call({...env,KAGGLE_JSON:'{}'},k,'GET','/v1/health')).status,503);
});
await test('unknown quota schema never enables compute', async () => {
  const env = environment(), k = kaggleDouble({quota:{}});
  const result = await (await call(env,k,'GET','/v1/health')).json();
  assert.equal(result.kaggle.paid_scaling_off,false);
  assert.equal(result.compute_enabled,false);
});

await test('missing paid-scaling flag: reported as not explicit, CPU-only sessions still admitted', async () => {
  // User decision 2026-11-29 ("continue only if free"): pay-to-scale is a flag of the accelerator
  // (GPU/TPU) quotas; this Worker only ever starts CPU sessions (enableGpu/enableTpu false), which
  // use no accelerator quota. An omitted flag (proto3 omits false) is reported as not explicit,
  // but no longer blocks CPU. An explicit true/null, an unreadable or unknown quota still blocks.
  const env = environment(), k = kaggleDouble({quota:{gpuQuota:{totalTimeAllowed:'108000s'}}});
  const result = await (await call(env,k,'GET','/v1/health')).json();
  assert.equal(result.kaggle.reachable,true);
  assert.equal(result.kaggle.paid_scaling_off,false);
  assert.equal(result.kaggle.cpu_admitted,true);
  assert.equal(result.compute_enabled,true);
  const created = await call(env, k, 'POST', '/v1/jobs', {body: PNG});
  assert.equal(created.status, 202);
  for (const quota of [{gpuQuota:{totalTimeAllowed:'108000s',isPayToScaleEnabled:true}},
    {gpuQuota:{totalTimeAllowed:'108000s'},tpuQuota:{isPayToScaleEnabled:null}}, {}]) {
    const blocked = await call(environment(), kaggleDouble({quota}), 'POST', '/v1/jobs', {body: PNG});
    assert.equal(blocked.status, 503, JSON.stringify(quota));
  }
});
await test('upstream HTML error preserves HTTP status without exposing body', async () => {
  const env = environment(), k = {fetch: async () => new Response('<html>private upstream body</html>',{status:403})};
  const result = await (await call(env,k,'GET','/v1/health')).json();
  assert.equal(result.kaggle.http_status,403);
  assert.equal(result.kaggle.diagnostic_stage,'non_json');
  assert.equal(result.compute_enabled,false);
  assert.ok(!JSON.stringify(result).includes('private upstream body'));
});
await test('upstream fetch exception remains sanitized and fail-closed', async () => {
  const env=environment(), k={fetch:async()=>{throw new Error('private transport detail')}};
  const result=await(await call(env,k,'GET','/v1/health')).json();
  assert.equal(result.kaggle.diagnostic_stage,'fetch_failed');
  assert.equal(result.compute_enabled,false);
  assert.ok(!JSON.stringify(result).includes('private transport detail'));
});

await test('platform fetch retains global receiver in Worker runtime', async () => {
  const original=globalThis.fetch;
  const env=environment();
  let calls=0;
  globalThis.fetch=function(...args) {
    assert.equal(this,globalThis,'native fetch receiver must be globalThis');
    assert.equal(new URL(args[0]).hostname,'api.kaggle.com');
    calls++;
    return Promise.resolve(new Response(JSON.stringify({gpuQuota:{totalTimeAllowed:'108000s',isPayToScaleEnabled:false}}),{status:200}));
  };
  try {
    const request=new Request('https://worker.example/v1/health',{headers:{Authorization:'Bearer '+TOKEN}});
    const response=await worker.fetch(request,env,{});
    assert.equal(response.status,200);
    const result=await response.json();
    assert.equal(result.kaggle.reachable,true);
    assert.equal(calls,1);
  } finally { globalThis.fetch=original; }
});

await test('singleton coordinator serializes distinct regions and retains reservation after restart', async () => {
  const env={...environment(),MAX_ACTIVE:'1',MAX_NEW_PER_DAY:'1',REQUIRE_COORDINATOR:'1'};
  const data=new Map();
  let batches=0;
  const storage={getAlarm:async()=>data.get('testAlarm')??null,setAlarm:async t=>data.set('testAlarm',t),get:async(k)=>data.get(k),put:async(k,v)=>{
    if(typeof k==='object'){batches++;for(const [a,b] of Object.entries(k))data.set(a,b);}
    else data.set(k,v);
  },delete:async(k)=>data.delete(k)};
  const state={storage};
  const k=kaggleDouble();
  const original=globalThis.fetch;
  globalThis.fetch=k.fetch;
  try {
    let object=new ForgeCoordinator(state,env);
    env.COORDINATOR={idFromName:n=>n,get:n=>{assert.equal(n,'forge-f01-singleton-v1');return object;}};
    const [first,second]=await Promise.all([
      call(env,k,'POST','/v1/jobs',{body:PNG}),
      call(env,k,'POST','/v1/jobs',{body:realPng(129,128)})
    ]);
    assert.deepEqual([first.status,second.status].sort(),[202,429]);
    assert.equal(batches,1);
    assert.equal(k.uploads,1);
    const accepted=first.status===202?first:second;
    const job=await accepted.json();
    k.report=goodReport(job.id); // Concurrent polls can reach model verification; use the valid fixture report.
    assert.equal(JSON.parse(data.get('active')).length,1);
    assert.equal(env.JOBS.map.has('job:'+job.id),false);
    object=new ForgeCoordinator(state,env);
    const view=await(await call(env,k,'GET','/v1/health')).json();
    assert.equal(view.atomic_coordinator,true);
    assert.equal(view.limits.active,1);
    assert.equal(view.limits.today,1);
    // The browser has closed. Only alarm callbacks advance the real coordinator.
    for (let n=0;n<5;n++) {
      assert.ok(data.get('testAlarm'));
      data.delete('testAlarm');
      await object.alarm();
    }
    assert.equal(data.get('testAlarm'),undefined);
    assert.equal(k.calls.filter(x=>x==='SaveKernel').length,1);
    const terminal=await(await call(env,k,'GET','/v1/jobs/'+job.id)).json();
    assert.equal(terminal.state,'ready');
    assert.deepEqual(JSON.parse(data.get('active')),[]);
  } finally {globalThis.fetch=original;}
});
await test('a coordinator still running the previous deployment never admits more than the newest limits', async () => {
  // Run 46334920356: after a limit-0 deploy the singleton object kept its old environment (limit 1) for
  // minutes. The front Worker now carries its own limits; the object applies the stricter of the two.
  const data=new Map();
  const storage={getAlarm:async()=>data.get('testAlarm')??null,setAlarm:async t=>data.set('testAlarm',t),get:async(k)=>data.get(k),put:async(k,v)=>{if(typeof k==='object'){for(const [a,b] of Object.entries(k))data.set(a,b);}else data.set(k,v);},delete:async(k)=>data.delete(k)};
  const k=kaggleDouble();
  const original=globalThis.fetch;
  globalThis.fetch=k.fetch;
  try {
    const stale={...environment(),MAX_ACTIVE:'1',MAX_NEW_PER_DAY:'1',REQUIRE_COORDINATOR:'1'};
    const object=new ForgeCoordinator({storage},stale);
    const front={...stale,MAX_NEW_PER_DAY:'0',COORDINATOR:{idFromName:n=>n,get:()=>object}};
    assert.equal((await call(front,k,'POST','/v1/jobs',{body:PNG})).status,429);
    assert.equal((await(await call(front,k,'GET','/v1/health')).json()).limits.max_new_per_day,0);
    // A client cannot raise the limit with its own copy of the internal header.
    const forged=await call(front,k,'POST','/v1/jobs',{body:PNG,headers:{'x-forge-front-limits':JSON.stringify({max_new_per_day:3,max_active:3})}});
    assert.equal(forged.status,429);
    assert.equal(k.uploads,0);
  } finally {globalThis.fetch=original;}
});
await test('required coordinator missing refuses live API without Kaggle calls',async()=>{
  const env={...environment(),REQUIRE_COORDINATOR:'1'},k=kaggleDouble();
  assert.equal((await call(env,k,'GET','/v1/health')).status,503);
  assert.deepEqual(k.calls,[]);
});

await test('Supabase account check: read only, identity verified, no shared-key or job bypass',async()=>{
  const id='12345678-1234-1234-1234-123456789abc', jwt='aaa.bbb.ccc';
  const env={...environment(),SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture'};
  const calls=[];
  const make=(rows=[],opts={})=>({fetch:async(url,init)=>{
    calls.push(url);
    assert.equal(new URL(url).origin,'https://josgrvtrlgkmxtnajqbh.supabase.co');
    assert.equal(init.method,'GET');
    assert.equal(init.redirect,'manual');
    assert.equal(init.headers['Cache-Control'],'no-store');
    assert.equal('cache' in init,false);
    assert.equal(init.headers.Authorization,'Bearer '+jwt);
    assert.equal(init.headers.apikey,'sb_publishable_fixture');
    if(opts.fail) throw Error('private transport');
    if(url.endsWith('/auth/v1/user'))return new Response(JSON.stringify({id,role:'authenticated',is_anonymous:!!opts.anonymous}),{status:opts.status||200});
    assert.ok(url.includes('user_id=eq.'+id));
    return new Response(JSON.stringify(rows),{status:200});
  }});
  for(const t of ['',TOKEN,'invalid'])assert.equal((await call(env,make(),'GET','/v1/account',{token:t})).status,401);
  assert.deepEqual(calls,[]);
  const good=await call(env,make([{user_id:id,generation_enabled:true,daily_limit:2}]),'GET','/v1/account',{token:jwt});
  assert.equal(good.status,200);
  assert.deepEqual(await good.json(),{user_id:id,generation_enabled:true,daily_limit:2,generation_api_ready:false});
  assert.equal(good.headers.get('cache-control'),'no-store');
  const absent=await (await call(env,make(),'GET','/v1/account',{token:jwt})).json();
  assert.equal(absent.generation_enabled,false);
  assert.equal(absent.generation_api_ready,false);
  assert.equal((await call(env,make([],{status:401}),'GET','/v1/account',{token:jwt})).status,401);
  assert.equal((await call(env,make([],{anonymous:true}),'GET','/v1/account',{token:jwt})).status,401);
  assert.equal((await call(env,make([{user_id:'other',generation_enabled:true,daily_limit:2}]),'GET','/v1/account',{token:jwt})).status,503);
  assert.equal((await call(env,make([],{fail:true}),'GET','/v1/account',{token:jwt})).status,503);
  assert.equal((await call(env,make(),'POST','/v1/jobs',{token:jwt,body:PNG})).status,401);
  assert.equal((await call(env,make(),'GET','/v1/jobs/'+'0'.repeat(64),{token:jwt})).status,401);
  assert.equal((await call(env,make(),'GET','/v1/account',{token:jwt,origin:'https://evil.example'})).status,403);
  assert.equal(env.JOBS.map.size,0);
});

await test('Account ownership and quota: atomic coordinator, no cross-user or legacy model access', async()=>{
  const A='12345678-1234-1234-1234-123456789abc',B='22345678-1234-1234-1234-123456789abc';
  const a='aaa.bbb.ccc',b='ddd.eee.fff',blocked='ggg.hhh.iii';
  const data=new Map(), storage={getAlarm:async()=>data.get('testAlarm')??null,setAlarm:async t=>data.set('testAlarm',t),get:async(k)=>data.get(k),put:async(k,v)=>{if(typeof k==='object'){for(const [x,y] of Object.entries(k))data.set(x,y);}else data.set(k,v);},delete:async(k)=>data.delete(k)};
  const k=kaggleDouble(), original=globalThis.fetch;
  const env={...environment(),MAX_ACTIVE:'1',MAX_NEW_PER_DAY:'10',REQUIRE_COORDINATOR:'1',FORGE_ACCOUNT_JOBS:'1',SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture'};
  const upstream=async(url,init)=>{
    if(new URL(url).hostname!=='josgrvtrlgkmxtnajqbh.supabase.co')return k.fetch(url,init);
    const tok=init.headers.Authorization?.slice(7);
    const id=tok===a?A:tok===b?B:tok===blocked?B:null;
    if(!id)return new Response('{}',{status:401});
    if(url.endsWith('/auth/v1/user'))return new Response(JSON.stringify({id,role:'authenticated',is_anonymous:false}));
    assert.ok(url.includes('user_id=eq.'+id));
    return new Response(JSON.stringify(tok===blocked?[]:[{user_id:id,generation_enabled:true,daily_limit:1}]));
  };
  const caller={fetch:upstream}; globalThis.fetch=upstream;
  try {
    let object=new ForgeCoordinator({storage},env);
    env.COORDINATOR={idFromName:n=>n,get:()=>object};
    const post=(token,body=PNG)=>call(env,caller,'POST','/v1/jobs',{token,body});
    assert.equal((await post(blocked)).status,403);
    assert.equal((await call({...env,COORDINATOR:undefined},caller,'POST','/v1/jobs',{token:a,body:PNG})).status,503);
    assert.equal((await call(env,caller,'GET','/v1/health',{token:a})).status,403);
    const responses=await Promise.all([post(a),post(b)]);
    assert.deepEqual(responses.map(r=>r.status).sort(),[202,404]);
    const owner=responses[0].status===202?a:b, other=owner===a?b:a, ownerId=owner===a?A:B;
    const id=sha(PNG), day='day:'+new Date().toISOString().slice(0,10);
    assert.equal(JSON.parse(data.get('job:'+id)).owner_id,ownerId);
    assert.equal(data.get(day+':user:'+ownerId),'1');
    assert.equal(data.get(day),'1');
    assert.equal(k.uploads,1);
    assert.equal((await post(owner)).status,200);
    for(const suffix of ['', '/model','/textured']) {
      assert.equal((await call(env,caller,'GET','/v1/jobs/'+id+suffix,{token:other,headers:{'x-forge-user':ownerId}})).status,404);
    }
    k.report=goodReport(id);
    for(let i=0;i<8;i++) await call(env,caller,'GET','/v1/jobs/'+id,{token:owner});
    assert.equal(JSON.parse(data.get('job:'+id)).state,'ready');
    assert.equal((await call(env,caller,'GET','/v1/jobs/'+id+'/model',{token:owner})).status,200);
    assert.equal((await call(env,caller,'GET','/v1/jobs/'+id+'/model',{token:other})).status,404);
    object=new ForgeCoordinator({storage},env);
    assert.equal((await post(owner,realPng(130,128))).status,429);
    assert.equal((await post(other,realPng(131,128))).status,202);
    assert.equal(k.uploads,2);
    const legacy=sha(realPng(132,128));
    data.set('job:'+legacy,JSON.stringify({id:legacy,state:'ready'}));
    assert.equal((await call(env,caller,'GET','/v1/jobs/'+legacy,{token:owner})).status,404);
    assert.equal((await post(owner,realPng(132,128))).status,404);
    assert.equal((await call({...env,FORGE_ACCOUNT_JOBS:'0'},caller,'GET','/v1/jobs/'+id,{token:owner})).status,401);
  } finally{globalThis.fetch=original;}
});

await test('Supabase native fetch receiver and safe diagnostic stages',async()=>{
  const env={...environment(),SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture'};
  const original=globalThis.fetch, token='aaa.bbb.ccc';
  const req=()=>new Request('https://worker.example/v1/account',{headers:{Authorization:'Bearer '+token}});
  let count=0;
  try{
    globalThis.fetch=function(url,init){
      assert.equal(this,globalThis);count++;
      assert.equal(init.redirect,'manual');
      assert.equal(init.headers['Cache-Control'],'no-store');
      assert.equal('cache' in init,false);
      return Promise.resolve(new Response('{}',{status:403}));
    };
    assert.equal((await worker.fetch(req(),env,{})).status,401);
    assert.equal(count,1);
    globalThis.fetch=async()=>{throw new TypeError('SECRET_DETAIL')};
    const r=await worker.fetch(req(),env,{});
    assert.equal(r.status,503);
    assert.equal((await r.json()).error,'Hesap hizmetine erişilemiyor (transport_type)');
    globalThis.fetch=async()=>new Response('',{status:302,headers:{Location:'https://elsewhere.example'}});
    const red=await worker.fetch(req(),env,{});
    assert.equal(red.status,503);
    assert.equal((await red.json()).error,'Hesap hizmetine erişilemiyor (HTTP 302)');
  }finally{globalThis.fetch=original}
});

await test('Account preview: HttpOnly session, refresh, logout, CSRF and no generation access',async()=>{
  const id='12345678-1234-1234-1234-123456789abc',jwt='aaa.bbb.ccc',refresh='opaque-refresh';
  const env={...environment(),SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture'};
  let n=0;
  const fake={fetch:async(url,init)=>{
    n++;assert.equal(new URL(url).hostname,'josgrvtrlgkmxtnajqbh.supabase.co');assert.equal(init.redirect,'manual');
    if(url.includes('/token?grant_type=')){
      const body=JSON.parse(init.body);
      if(url.endsWith('password')){assert.equal(body.email,'test@example.invalid');assert.equal(body.password,'test-password');}
      else assert.equal(body.refresh_token,refresh);
      return new Response(JSON.stringify({access_token:jwt,refresh_token:refresh,expires_in:3600}));
    }
    if(url.includes('/logout?scope=local')){assert.equal(init.headers.Authorization,'Bearer '+jwt);return new Response(null,{status:204});}
    if(url.endsWith('/auth/v1/user'))return new Response(JSON.stringify({id,role:'authenticated',is_anonymous:false}));
    return new Response(JSON.stringify([{user_id:id,generation_enabled:true,daily_limit:1}]));
  }};
  const cookie='__Secure-forge-access='+jwt+'; __Secure-forge-refresh='+refresh;
  const req=(method,action,body,extra={})=>worker.fetch(new Request('https://worker.example'+action,{method,body:body===undefined?undefined:JSON.stringify(body),headers:{...(method==='POST'?{Origin:'https://worker.example','Content-Type':'application/json'}:{}),...extra}}),env,{},fake.fetch);
  const page=await req('GET','/hesap');assert.equal(page.status,200);assert.match(page.headers.get('content-security-policy'),/frame-ancestors 'none'/);assert.match(await page.text(),/E-posta/);
  assert.deepEqual(await (await req('GET','/v1/session/status')).json(),{signed_in:false,can_refresh:false});
  assert.equal((await req('POST','/v1/session/login',{},{Origin:'https://evil.example'})).status,403);
  assert.equal((await req('POST','/v1/session/login',{},{Origin:''})).status,403);
  assert.equal(n,0);
  const login=await req('POST','/v1/session/login',{email:'test@example.invalid',password:'test-password'});
  assert.equal(login.status,200);
  const result=await login.text();assert.ok(!result.includes(jwt)&&!result.includes(refresh)&&!result.includes('test-password'));
  assert.equal(JSON.parse(result).account.generation_api_ready,false);
  const set=login.headers.getSetCookie();assert.equal(set.length,2);assert.ok(set.every(s=>s.includes('HttpOnly')&&s.includes('Secure')&&s.includes('SameSite=Strict')&&s.includes('Path=/v1/session')));
  assert.equal((await req('GET','/v1/session/status',undefined,{Cookie:cookie})).status,200);
  assert.deepEqual(await (await req('GET','/v1/session/status',undefined,{Cookie:'__Secure-forge-refresh='+refresh})).json(),{signed_in:false,can_refresh:true});
  assert.equal((await req('POST','/v1/session/refresh',{},{Cookie:'__Secure-forge-refresh='+refresh})).headers.getSetCookie().length,2);
  assert.equal((await req('GET','/v1/jobs/'+'0'.repeat(64),undefined,{Cookie:cookie})).status,401);
  const logout=await req('POST','/v1/session/logout',{},{Cookie:cookie});assert.equal(logout.status,200);assert.equal((await logout.json()).revoked,true);
  assert.ok(logout.headers.getSetCookie().every(s=>s.includes('Max-Age=0')));
  assert.equal(env.JOBS.map.size,0);
});

await test('cookie bridge: authenticated generation, missing cookie and cross origin fail closed',async()=>{
  const id='12345678-1234-1234-1234-123456789abc',jwt='aaa.bbb.ccc',k=kaggleDouble();
  const data=new Map(),storage={getAlarm:async()=>data.get('testAlarm')??null,setAlarm:async t=>data.set('testAlarm',t),get:async(k)=>data.get(k),put:async(k,v)=>{if(typeof k==='object'){for(const [x,y] of Object.entries(k))data.set(x,y);}else data.set(k,v)},delete:async(k)=>data.delete(k)};
  const env={...environment(),FORGE_ACCOUNT_JOBS:'1',SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture',REQUIRE_COORDINATOR:'1'};
  const original=globalThis.fetch;
  globalThis.fetch=async(url,init)=>{
    if(new URL(url).hostname!=='josgrvtrlgkmxtnajqbh.supabase.co')return k.fetch(url,init);
    if(init.headers.Authorization!=='Bearer '+jwt)return new Response('{}',{status:401});
    if(url.endsWith('/auth/v1/user'))return new Response(JSON.stringify({id,role:'authenticated',is_anonymous:false}));
    return new Response(JSON.stringify([{user_id:id,generation_enabled:true,daily_limit:2}]));
  };
  const object=new ForgeCoordinator({storage},env);
  env.COORDINATOR={idFromName:n=>n,get:()=>object};
  const req=(method,path,opts={})=>worker.fetch(new Request('https://worker.example'+path,{method,body:method==='POST'?PNG:undefined,headers:{Origin:'https://worker.example',...(method==='POST'?{'Content-Type':'image/png'}:{}),Cookie:'__Secure-forge-access='+jwt,...opts}}),env,{});
  try{
    assert.equal((await req('POST','/v1/session/jobs',{Cookie:''})).status,401);
    assert.equal((await req('POST','/v1/session/jobs',{Origin:'https://evil.example'})).status,403);
    assert.equal((await req('POST','/v1/session/jobs',{'Sec-Fetch-Site':'same-site'})).status,403);
    assert.equal(k.uploads,0);
    const accepted=await req('POST','/v1/session/jobs',{Authorization:'Bearer '+TOKEN});
    assert.equal(accepted.status,202);
    const job=await accepted.json();assert.equal(JSON.parse(data.get('job:'+job.id)).owner_id,id);
    assert.equal((await req('GET','/v1/session/jobs/'+job.id)).status,200);
    assert.equal((await req('GET','/v1/session/jobs/'+job.id,{Cookie:''})).status,401);
    assert.equal((await req('GET','/v1/session/jobs/'+job.id+'/model',{'Sec-Fetch-Site':'cross-site'})).status,403);
    assert.equal(k.uploads,1);
    env.MAX_ACTIVE='3'; env.MAX_NEW_PER_DAY='3';
    const operator=await call(env,k,'POST','/v1/jobs?mode=animated',{body:PNG});
    assert.equal(operator.status,202);
    const owned=await req('POST','/v1/session/jobs?mode=animated');
    assert.equal(owned.status,202);
    const own=await owned.json(), op=await operator.json();
    assert.notEqual(own.id,op.id);
    assert.equal(own.mode,'animated');
    assert.equal(JSON.parse(data.get('job:'+own.id)).inference_id,op.id);
    assert.equal((await req('GET','/v1/session/jobs/'+op.id)).status,404);
  }finally{globalThis.fetch=original}
});

await test('animated CPU submission uses a separate id and refuses a static GLB with a forged character report',async()=>{
  const env=environment(), k=kaggleDouble({statusSeq:[{status:2}]});
  const source=sha(PNG), id=sha('forge:animated:v1:'+source), url='/v1/kaggle-jobs';
  assert.equal((await call(env,k,'POST',url+'?mode=bogus',{body:PNG})).status,400);
  const initial=await (await call(env,k,'POST',url+'?mode=animated',{body:PNG})).json();
  assert.equal(initial.id,id);
  assert.equal(initial.mode,'animated');
  assert.notEqual(id,source);
  const old=await (await call(env,k,'POST',url,{body:PNG})).json();
  assert.equal(old.id,source);
  assert.equal((await (await call(env,k,'GET',url+'/'+id)).json()).status,'submitted');
  const session=[...k.kernels.values()][0];
  assert.equal(session.enableGpu,false);
  assert.equal(session.enableTpu,false);
  assert.equal(session.isPrivate,true);
  assert.equal(session.sessionTimeoutSeconds,3600);
  assert.match(session.text,/kaggle_character[.]py/);
  assert.ok(session.text.includes(id) && session.text.includes(source));
  execFileSync('python3',['-c',"import sys;compile(sys.stdin.read(),'kernel','exec')"],{input:session.text});
  k.report={...goodReport(id),original_sha256:source,engine:'TripoSR',model_revision:'5b521936b01fbe1890f6f9baed0254ab6351c04a'};
  Object.assign(k.report.mobile,{profile:'animated',joints:26,clips:['attack','death','hurt','idle','walk'],khronos:{errors:0,warnings:0}});
  await call(env,k,'GET',url+'/'+id);
  assert.equal((await (await call(env,k,'GET',url+'/'+id)).json()).status,'error');
  assert.equal((await call(env,k,'GET',url+'/'+id+'/model')).status,409);
});
