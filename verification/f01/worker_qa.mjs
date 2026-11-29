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
import worker from '../../studio/cloud-ai/worker/forge_worker.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const MODEL = fs.readFileSync(path.join(here, 'evidence/models/armor-mobile.glb'));
function chunk(type, data) {
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length, 0);
  out.write(type, 4, 'ascii');
  data.copy(out, 8);
  out.writeUInt32BE(zlib.crc32(out.subarray(4, 8 + data.length)), 8 + data.length);
  return out;
}
// A real 128x128 RGB PNG (F01.01 intake decodes the header; random bytes are refused).
function realPng(width = 128, height = 128) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 2;
  const rows = Buffer.alloc((width * 3 + 1) * height);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) rows.set([x * 2, y * 2, 128], y * (width * 3 + 1) + 1 + x * 3);
  }
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
const PNG = realPng();
const sha = b => crypto.createHash('sha256').update(b).digest('hex');
const TOKEN = 'forge-worker-test-access-key-not-real-0123456789';

class KV {
  constructor() { this.map = new Map(); }
  async get(key, type) {
    if (!this.map.has(key)) return null;
    const v = this.map.get(key);
    if (type === 'json') return JSON.parse(v);
    if (type === 'arrayBuffer') return v.buffer.slice(v.byteOffset, v.byteOffset + v.byteLength);
    return typeof v === 'string' ? v : Buffer.from(v).toString();
  }
  async put(key, value) { this.map.set(key, typeof value === 'string' ? value : Buffer.from(value)); }
  async delete(key) { this.map.delete(key); }
}

function kaggleDouble(options = {}) {
  const k = {calls: [], datasets: new Map(), kernels: new Map(), uploads: 0, statusSeq: options.statusSeq || [{}, {status: 1}, {status: 2}],
    quota: options.quota ?? {gpuQuota: {totalTimeAllowed: '108000s'}, tpuQuota: {}}, report: null, model: MODEL, outputHost: 'www.kaggleusercontent.com'};
  const reply = (status, body) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
  k.fetch = async (url, init = {}) => {
    const u = new URL(url);
    if (u.hostname === 'api.kaggle.com') {
      const method = u.pathname.split('/').pop();
      const body = init.body ? JSON.parse(init.body) : {};
      assert.equal(init.headers.Authorization, 'Bearer KGAT_test-token');
      k.calls.push(method);
      switch (method) {
        case 'GetAcceleratorQuotaStatistics':
          if (k.quota === 'fail') return reply(500, {error: 'down'});
          return reply(200, k.quota);
        case 'GetDatasetStatus':
          return k.datasets.has(body.datasetSlug) ? reply(200, {status: 'READY'}) : reply(404, {code: 404});
        case 'StartBlobUpload':
          return reply(200, {token: 'blob-token', createUrl: 'https://www.googleapis.com/upload/storage/v1/b/kaggle-data-sets/o?uploadType=resumable&id=1'});
        case 'CreateDataset':
          assert.equal(body.isPrivate, true);
          k.datasets.set(body.slug, {private: body.isPrivate});
          return reply(200, {status: 'ok'});
        case 'GetDataset':
          return reply(200, {isPrivate: true, currentVersionNumber: 1});
        case 'ListKernels':
          return reply(200, {kernels: [...k.kernels.keys()].map(ref => ({ref}))});
        case 'SaveKernel':
          if (options.saveDelay) await new Promise(r => setTimeout(r, options.saveDelay));
          k.kernels.set(body.slug, body);
          return reply(200, {ref: body.slug, versionNumber: 1});
        case 'GetKernelSessionStatus':
          return reply(200, k.statusSeq.length > 1 ? k.statusSeq.shift() : k.statusSeq[0]);
        case 'ListKernelSessionOutput':
          return reply(200, {files: [
            {fileName: 'forge-f01-auto/report.json', url: `https://${k.outputHost}/out/report.json?sig=1`},
            {fileName: 'forge-f01-auto/mobile.glb', url: `https://${k.outputHost}/out/mobile.glb?sig=1`},
          ]});
        default:
          throw new Error('unexpected Kaggle method ' + method);
      }
    }
    if (u.hostname === 'www.googleapis.com' && init.method === 'PUT') { k.uploads++; return new Response('', {status: 200}); }
    if (u.pathname === '/out/report.json') return new Response(JSON.stringify(k.report));
    if (u.pathname === '/out/mobile.glb') return new Response(k.model);
    throw new Error('unexpected fetch ' + url);
  };
  return k;
}

function environment() {
  return {JOBS: new KV(), KAGGLE_OWNER: 'fixture', KAGGLE_API_TOKEN: 'KGAT_test-token', FORGE_ACCESS_TOKEN: TOKEN,
    ALLOWED_ORIGINS: 'https://forge.example', MAX_ACTIVE: '3', MAX_NEW_PER_DAY: '10', CLAIM_WAIT_MS: '20'};
}

const call = (env, k, method, pathname, {body, token = TOKEN, origin = 'https://forge.example', type = 'application/octet-stream',
  scheme = 'https'} = {}) =>
  worker.fetch(new Request(scheme + '://worker.example' + pathname, {
    method, body, headers: {...(token ? {Authorization: 'Bearer ' + token} : {}), ...(origin ? {Origin: origin} : {}),
      ...(body ? {'Content-Type': type} : {})}}), env, {}, k.fetch);

function goodReport(id, model = MODEL) {
  return {job_id: id, original_sha256: id, engine: 'TripoSG', actual_inference: true,
    model_revision: '2c1c516d22d58db486a058d98d31bb6177344e06',
    mobile: {gate_passed: true, glb_sha256: sha(model), glb_bytes: model.length, triangles: 58498, vertices: 29245}};
}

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
  assert.deepEqual(states, ['submitted', 'running', 'running', 'verifying', 'ready', 'ready']);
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
    + 'paths = {"forge_image.py": "studio/cloud-ai", "forge_mask.py": "studio/cloud-ai", "forge_orient.py": "studio/cloud-ai", "forge_color.py": "studio/cloud-ai", "triposg_cpu.py": "studio/cloud-ai"}\n'
    + 'for n, src in FORGE_FILES.items():\n    assert (root / paths.get(n, "verification/f01") / n).read_text() == src, n\n'
    + 'assert FORGE_JOB_ID == FORGE_IMAGE_SHA256 and FORGE_BF16 is False\nprint(len(FORGE_FILES))\n');
  try {
    assert.equal(execFileSync('python3', [script]).toString().trim(), '9');
    execFileSync('python3', ['-c', 'import sys; compile(open(sys.argv[1]).read(), "k", "exec")', script]);
  } finally { fs.rmSync(script, {force: true}); }
  const download = await call(env, k, 'GET', `/v1/jobs/${job.id}/model`);
  assert.equal(download.status, 200);
  assert.equal(download.headers.get('content-type'), 'model/gltf-binary');
  assert.equal(sha(Buffer.from(await download.arrayBuffer())), sha(MODEL));
  assert.deepEqual(JSON.parse(await env.JOBS.get('active')), []);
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
  assert.deepEqual(view.kaggle, {reachable: true, paid_scaling_off: true});
  assert.equal(view.kv, true);
  assert.equal(view.compute_enabled, true);
  assert.deepEqual(view.limits, {max_active: 3, max_new_per_day: 10, active: 0, today: 0});
  assert.deepEqual(k.calls, ['GetAcceleratorQuotaStatistics']);     // nothing created, nothing started
  assert.equal(env.JOBS.map.size, 0);                                 // nothing written
  const paid = kaggleDouble({quota: {gpuQuota: {isPayToScaleEnabled: true}}});
  const closed = await (await call({...env, MAX_NEW_PER_DAY: '0'}, paid, 'GET', '/v1/health')).json();
  assert.deepEqual(closed.kaggle, {reachable: true, paid_scaling_off: false});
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

console.log(JSON.stringify({worker_tests: results.length}));
