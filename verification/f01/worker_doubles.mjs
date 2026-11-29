// Test doubles for the Cloudflare Worker: in-memory KV, a stateful local Kaggle API
// double, a real PNG and a matching session report. Shared by worker_qa.mjs and
// worker_editor_qa.mjs; no network, no Kaggle or Cloudflare account.
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import zlib from 'node:zlib';

export const here = path.dirname(fileURLToPath(import.meta.url));
export const MODEL = fs.readFileSync(path.join(here, 'evidence/models/armor-mobile.glb'));
function chunk(type, data) {
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length, 0);
  out.write(type, 4, 'ascii');
  data.copy(out, 8);
  out.writeUInt32BE(zlib.crc32(out.subarray(4, 8 + data.length)), 8 + data.length);
  return out;
}
// A real 128x128 RGB PNG (F01.01 intake decodes the header; random bytes are refused).
export function realPng(width = 128, height = 128) {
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
export const PNG = realPng();
export const sha = b => crypto.createHash('sha256').update(b).digest('hex');
export const TOKEN = 'forge-worker-test-access-key-not-real-0123456789';

export class KV {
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

export function kaggleDouble(options = {}) {
  const k = {calls: [], datasets: new Map(), kernels: new Map(), uploads: 0, statusSeq: options.statusSeq || [{}, {status: 1}, {status: 2}],
    quota: options.quota ?? {gpuQuota: {totalTimeAllowed: '108000s', isPayToScaleEnabled: false}, tpuQuota: {}}, report: null, model: MODEL, outputHost: 'www.kaggleusercontent.com'};
  const reply = (status, body) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
  k.fetch = async (url, init = {}) => {
    const u = new URL(url);
    if (u.hostname === 'api.kaggle.com') {
      const method = u.pathname.split('/').pop();
      const body = init.body ? JSON.parse(init.body) : {};
      assert.equal(init.headers.Authorization, options.authorization || 'Bearer KGAT_test-token');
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
            ...(k.textured ? [{fileName: 'forge-f01-auto/textured.glb', url: `https://${k.outputHost}/out/textured.glb?sig=1`}] : []),
          ]});
        default:
          throw new Error('unexpected Kaggle method ' + method);
      }
    }
    if (u.hostname === 'www.googleapis.com' && init.method === 'PUT') { k.uploads++; return new Response('', {status: 200}); }
    if (u.pathname === '/out/report.json') return new Response(JSON.stringify(k.report));
    if (u.pathname === '/out/mobile.glb') return new Response(k.model);
    if (u.pathname === '/out/textured.glb' && k.textured) return new Response(k.textured);
    throw new Error('unexpected fetch ' + url);
  };
  return k;
}

export function goodReport(id, model = MODEL) {
  return {job_id: id, original_sha256: id, engine: 'TripoSG', actual_inference: true,
    model_revision: '2c1c516d22d58db486a058d98d31bb6177344e06',
    mobile: {gate_passed: true, glb_sha256: sha(model), glb_bytes: model.length, triangles: 58498, vertices: 29245}};
}
