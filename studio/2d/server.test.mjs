import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { request } from 'node:http';
import { createForge2DServer } from './server.mjs';

// Valid test-only PNGs for the bounded transport checks.
const PIXEL = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a/lkAAAAASUVORK5CYII=', 'base64');
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAMAAAADAAQAAAAB6p1GqAAAAKUlEQVR4nO3JsQEAAATAMPz/Mw+wmtKxyY69Oj4AAAAAAAAAAAAAAI8w0OECf+YrHuUAAAAASUVORK5CYII=', 'base64');
const WRONG_RATIO = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAYAAAACAAQAAAAAqy4OmAAAAMElEQVR4nO3LMQEAAAjDMMC/Z9Cwm/Rueitrwh8AAAAAAAAAAAAAAAAAAAAAgHfgAMEdAf+dmMWAAAAAAElFTkSuQmCC', 'base64');
const requestData = { provider: 'mock', prompt: 'Yıldızlı taş avlu', width: 256, height: 256, model: 'mock-model' };
const mock = generate => ({ id: 'mock', label: 'Mock (test only)', available: true, reason: '',
  models: [{ id: 'mock-model', label: 'test only' }], reference: false, seed: true, maxSide: 768, waitSeconds: 46, generate });
const opens = new Set();
async function listen(options) {
  const { server } = createForge2DServer(options);
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  opens.add(server);
  const port = server.address().port, origin = `http://127.0.0.1:${port}`;
  return { server, port, origin };
}
let disabled;
before(async () => { disabled = await listen({ env: {} }); });
after(async () => { await Promise.all([...opens].map(s => new Promise(r => s.close(r)))); });
function call(instance, { path = '/api/generate', method = 'POST', body = requestData, headers = {} } = {}) {
  const data = body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const req = request(instance.origin + path, {
      method, headers: method === 'POST'
        ? { Origin: instance.origin, 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data ?? ''), ...headers }
        : headers,
    }, res => {
      const bufs = [];
      res.on('data', c => bufs.push(c));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, bytes: Buffer.concat(bufs), json: () => JSON.parse(Buffer.concat(bufs)) }));
    });
    req.on('error', reject);
    req.end(method === 'POST' ? data : undefined);
  });
}
test('default disables paid/unconfigured providers; public caps carry no endpoint or key', async () => {
  const config = await call(disabled, { path: '/api/capabilities', method: 'GET' });
  assert.equal(config.status, 200);
  assert.deepEqual(config.json().providers.map(p => [p.id, p.available]), [['pollinations', false], ['comfy', false], ['cf-klein-qa', false]]);
  assert.doesNotMatch(config.bytes.toString(), /COMFY_API_TOKEN|http:\/\//);
  assert.equal((await call(disabled, { body: { ...requestData, provider: 'pollinations', model: 'sana' } })).status, 503);
});
test('Classic capability reflects no seed/reference, one shared 46-second slot', async () => {
  const s = await listen({ env: { POLLINATIONS_MODE: 'classic-free' } });
  const provider = (await call(s, { path: '/api/capabilities', method: 'GET' })).json().providers[0];
  assert.equal(provider.available, true);
  assert.equal(provider.seed, false);
  assert.equal(provider.reference, false);
  assert.equal(provider.waitSeconds, 46);
  assert.equal((await call(s, { body: { ...requestData, provider: 'pollinations', model: 'sana', seed: 42 } })).status, 400);
});
test('host, cross-site origin, same-origin metadata, query secrets and unknown clients denied', async () => {
  let calls = 0;
  const s = await listen({ env: {}, providers: [mock(() => { calls++; throw Error(); })] });
  assert.equal((await call(s, { headers: { Host: 'attacker.invalid' } })).status, 400);
  assert.equal((await call(s, { headers: { Origin: 'https://attacker.invalid' } })).status, 403);
  assert.equal((await call(s, { headers: { Origin: 'null' } })).status, 403);
  assert.equal((await call(s, { headers: { 'Sec-Fetch-Site': 'cross-site' } })).status, 403);
  assert.equal((await call(s, { path: '/api/generate?token=test' })).status, 404);
  assert.equal((await call(s, { path: '/%2e%2e/server.mjs', method: 'GET' })).status, 404);
  assert.equal((await call(s, { body: { ...requestData, url: 'https://attacker.invalid' } })).status, 400);
  assert.equal(calls, 0);
});
test('rejects malformed JSON, wrong MIME, unknown model, unsupported reference and oversized body', async () => {
  const s = await listen({ env: {}, providers: [mock(() => { throw Error('unexpected backend call'); })] });
  for (const body of ['[1]', '{"broken"', { ...requestData, model: 'arbitrary' }, { ...requestData, width: 767 }, { ...requestData, prompt: ' ' }, { ...requestData, reference: 'data:image/png;base64,aaaa' }]) {
    assert.equal((await call(s, { body })).status, 400);
  }
  assert.equal((await call(s, { headers: { 'Content-Type': 'text/plain' } })).status, 415);
  assert.equal((await call(s, { headers: { 'Content-Encoding': 'gzip' } })).status, 415);
  assert.equal((await call(s, { body: 'a'.repeat(4 * 1024 ** 2) })).status, 413);
});
test('successful image MIME, bytes and requested vs actual dimensions are preserved', async () => {
  const s = await listen({ env: {}, providers: [mock(({ prompt, signal }) => {
    assert.equal(prompt, 'Yıldızlı taş avlu'); assert.equal(signal.aborted, false);
    return { mime: 'image/png', bytes: PNG };
  })] });
  const r = await call(s);
  assert.equal(r.status, 200);
  assert.equal(r.headers['content-type'], 'image/png');
  assert.equal(r.headers['content-length'], '' + PNG.length);
  assert.equal(r.headers['x-forge2d-width'], '192');
  assert.equal(r.headers['x-forge2d-requested-width'], '256');
  assert.equal(r.headers['referrer-policy'], 'no-referrer');
  assert.deepEqual(r.bytes, PNG);
  const cooldown = await call(s);
  assert.equal(cooldown.status, 429);
  assert.equal(cooldown.json().code, 'QUOTA_EXHAUSTED_PRE_ACCEPTANCE');
  assert.equal(cooldown.json().fallbackAllowed, true);
  assert.equal(cooldown.headers['retry-after'], '46');
});
test('invalid bytes and provider error secrets never escape', async () => {
  const malformed = await listen({ env: {}, providers: [mock(() => ({ mime: 'image/png', bytes: Buffer.from('<html>SECRET</html>') }))] });
  const bad = await call(malformed);
  assert.equal(bad.status, 502);
  assert.doesNotMatch(bad.bytes.toString(), /SECRET/);
  let tick = 1000;
  const throttled = await listen({ env: {}, now: () => tick, providers: [mock(() => { throw Object.assign(new Error('SECRET'), { status: 429, retryAfterSeconds: 99, code: 'QUOTA_EXHAUSTED_PRE_ACCEPTANCE', fallbackAllowed: true }); })] });
  const first = await call(throttled);
  assert.equal(first.status, 429);
  assert.equal(first.json().code, 'PROVIDER_RATE_LIMIT');
  assert.equal(first.json().fallbackAllowed, undefined);
  assert.equal(first.headers['retry-after'], '99');
  assert.doesNotMatch(first.bytes.toString(), /SECRET/);
  tick += 46_000;
  assert.equal((await call(throttled)).headers['retry-after'], '53');
});
test('bounds active work globally and aborts timed out adapter', async () => {
  let started;
  const beginning = new Promise(r => { started = r; });
  let sawAbort = false;
  const s = await listen({ env: {}, timeoutMs: 200, providers: [mock(({signal}) => {
    started();
    signal.addEventListener('abort', () => { sawAbort = true; }, { once: true });
    return new Promise(() => {});
  })] });
  const first = call(s);
  await beginning;
  assert.equal((await call(s)).status, 429);
  assert.equal((await first).status, 504);
  assert.ok(sawAbort);
});
test('external binding fails closed without valid HTTPS origin and strong password; auth protects all routes', async () => {
  assert.throws(() => createForge2DServer({ env: { FORGE2D_HOST: '0.0.0.0' } }), /HTTPS/);
  assert.throws(() => createForge2DServer({ env: { FORGE2D_PUBLIC_ORIGIN: 'http://studio.example', FORGE2D_PASSWORD: 'synthetic-test-passphrase' } }), /HTTPS/);
  assert.throws(() => createForge2DServer({ env: { FORGE2D_PUBLIC_ORIGIN: 'https://studio.example', FORGE2D_PASSWORD: 'short' } }), /20/);
  const s = await listen({ env: { FORGE2D_PUBLIC_ORIGIN: 'https://studio.example', FORGE2D_PASSWORD: 'synthetic-test-passphrase' } });
  const headers = { Host: 'studio.example' };
  assert.equal((await call(s, { path: '/api/capabilities', method: 'GET', headers })).status, 401);
  headers.Authorization = 'Basic ' + Buffer.from('forge:synthetic-test-passphrase').toString('base64');
  assert.equal((await call(s, { path: '/api/capabilities', method: 'GET', headers })).status, 200);
  assert.equal((await call(s, { headers })).status, 403);
});

test('rejects a valid one-pixel PNG and a valid but implausibly shaped PNG', async () => {
  for (const bytes of [PIXEL, WRONG_RATIO]) {
    const s = await listen({ env: {}, providers: [mock(() => ({ mime: 'image/png', bytes }))] });
    const r = await call(s);
    assert.equal(r.status, 502);
    assert.equal(r.headers['x-forge2d-width'], undefined);
  }
});

test('CPU cannot be declared available solely by the verification flag', async () => {
  const s = await listen({ env: { FORGE2D_CPU_VERIFIED: '1', FORGE2D_CPU_MODE: 'own-host-sd15' } });
  const caps = (await call(s, { path: '/api/capabilities', method: 'GET' })).json();
  assert.ok(!caps.providers.some(p => p.id === 'cpu'));
  assert.equal((await call(s, { body: { ...requestData, provider: 'cpu', model: 'tiny-sd-cpu' } })).status, 400);
});

test('Cloudflare portrait QA is advertised off by default and never auto-fallback', async () => {
  const cfg = (await call(disabled,{path:'/api/capabilities',method:'GET'})).json();
  const qa = cfg.providers.find(p=>p.id==='cf-klein-qa');
  assert.equal(qa?.available,false);
  assert.equal(qa?.manualOnly,true);
  assert.deepEqual(qa?.exactSize,[512,768]);
  assert.equal(qa?.verifiedFree,false);
  const denied=await call(disabled,{body:{...requestData,provider:'cf-klein-qa',model:'flux-2-klein-4b',width:512,height:768}});
  assert.equal(denied.status,503);
});
test('Cloudflare QA server rejects nonportrait input and wrong size output; no fallback on QA cooldown', async () => {
  let sent=0;
  const p={...mock(()=>{sent++;return {mime:'image/png',bytes:PNG}}),id:'cf-klein-qa',exactSize:[512,768],manualOnly:true,minSide:128,step:8};
  const s=await listen({env:{},providers:[p]});
  const body={...requestData,provider:p.id,width:512,height:768};
  assert.equal((await call(s,{body:{...body,height:512}})).status,400);
  assert.equal(sent,0);
  assert.equal((await call(s,{body})).status,502);
  assert.equal(sent,1);
  const stopped=await call(s,{body});
  assert.equal(stopped.status,429);
  assert.equal(stopped.json().fallbackAllowed,undefined);
});
