// Tests for the Cloudflare Worker proxy (studio/cloud-ai/worker/forge_worker.mjs)
// against an in-memory KV and a stateful local Kaggle double. No network, no
// Kaggle account, no Cloudflare account. The served model is a real mobile GLB.
// Usage: node worker_qa.mjs
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import worker from '../../studio/cloud-ai/worker/forge_worker.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const MODEL = fs.readFileSync(path.join(here, 'evidence/models/armor-mobile.glb'));
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), crypto.randomBytes(64)]);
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
    ALLOWED_ORIGINS: 'https://forge.example', MAX_ACTIVE: '3', MAX_NEW_PER_DAY: '10'};
}

const call = (env, k, method, pathname, {body, token = TOKEN, origin = 'https://forge.example'} = {}) =>
  worker.fetch(new Request('https://worker.example' + pathname, {
    method, body, headers: {...(token ? {Authorization: 'Bearer ' + token} : {}), ...(origin ? {Origin: origin} : {}),
      ...(body ? {'Content-Type': 'application/octet-stream'} : {})}}), env, {}, k.fetch);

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
  assert.equal((await call(env, k, 'POST', '/v1/jobs', {body: Buffer.concat([PNG, Buffer.alloc(10 * 1024 * 1024)])})).status, 413);
  assert.deepEqual(k.calls, []);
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
    + 'paths = {"forge_mask.py": "studio/cloud-ai", "triposg_cpu.py": "studio/cloud-ai"}\n'
    + 'for n, src in FORGE_FILES.items():\n    assert (root / paths.get(n, "verification/f01") / n).read_text() == src, n\n'
    + 'assert FORGE_JOB_ID == FORGE_IMAGE_SHA256 and FORGE_BF16 is False\nprint(len(FORGE_FILES))\n');
  try {
    assert.equal(execFileSync('python3', [script]).toString().trim(), '6');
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

console.log(JSON.stringify({worker_tests: results.length}));
