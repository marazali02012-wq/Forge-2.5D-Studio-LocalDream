import { test } from 'node:test';
import assert from 'node:assert/strict';
import { generatePollinations, ProviderError } from './pollinations.mjs';

const env = { POLLINATIONS_MODE: 'classic-free', POLLINATIONS_API_KEY: 'must-not-leave-this-host' };
const input = { prompt: 'Özgün lale zırhı & kalkan #2', width: 512, height: 768, seed: -1, model: 'sana' };
// Stub upstream bytes for transport validation ONLY. Live proof is separate.
const jpegStub = Uint8Array.of(255,216,255,0,255,217);
function errorStatus(status) {
  return error => error instanceof ProviderError && error.status === status;
}
test('disabled by default; never calls upstream', async () => {
  await assert.rejects(generatePollinations(input, {}, () => assert.fail('upstream request')), errorStatus(503));
});
test('exact official GET route; safe Turkish path, only size params, no credentials or key', async () => {
  const out = await generatePollinations(input, env, async (url, init) => {
    assert.equal(url.origin, 'https://image.pollinations.ai');
    assert.equal(decodeURIComponent(url.pathname), '/prompt/' + input.prompt);
    assert.deepEqual(Object.fromEntries(url.searchParams), { width: '512', height: '768' });
    assert.equal(init.method, 'GET');
    assert.equal(init.redirect, 'error');
    assert.equal(init.credentials, 'omit');
    assert.equal(Object.keys(init.headers).join(','), 'accept');
    assert.ok(init.signal instanceof AbortSignal);
    return new Response(jpegStub, { headers: { 'content-type': 'image/jpeg' } });
  });
  assert.deepEqual(out, { bytes: jpegStub, mime: 'image/jpeg', model: 'sana' });
});
test('reject malformed, oversize, paid model, unsupported reference/seed without network', async () => {
  for (const invalid of [{ prompt: '..' }, { prompt: '.' }, { prompt: ' ' }, { prompt: 'x'.repeat(1001) }, { width: 769 }, { width: '512' }, { model: 'flux' }, { reference: 'https://invalid.test' }, { seed: 123 }]) {
    await assert.rejects(generatePollinations({ ...input, ...invalid }, env, () => assert.fail('upstream request')), errorStatus(400));
  }
});
test('no retry/key fallback on quota; propagate delay to caller', async () => {
  let attempts = 0;
  await assert.rejects(generatePollinations(input, env, async () => {
    attempts++; return new Response(null, { status: 429, headers: { 'retry-after': '63' } });
  }), error => errorStatus(429)(error) && error.retryAfter === 63);
  assert.equal(attempts, 1);
});
test('rejects paid-only upstream response, arbitrary MIME or false image header', async () => {
  for (const [response, status] of [
    [new Response(null, { status: 402 }), 503],
    [new Response('<script></script>', { headers: { 'content-type': 'image/svg+xml' } }), 502],
    [new Response('oops', { headers: { 'content-type': 'image/png' } }), 502],
    [new Response(jpegStub, { headers: { 'content-type': 'image/jpeg', 'content-length': String(5 * 1024 * 1024 + 1) } }), 502],
    [new Response(new Uint8Array(5 * 1024 * 1024 + 1), { headers: { 'content-type': 'image/jpeg' } }), 502],
  ]) {
    await assert.rejects(generatePollinations(input, env, async () => response), errorStatus(status));
  }
});
test('pre-cancelled job never calls upstream', async () => {
  await assert.rejects(generatePollinations({ ...input, signal: AbortSignal.abort() }, env, () => assert.fail('upstream request')), errorStatus(499));
});
