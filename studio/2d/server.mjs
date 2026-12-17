/** Standalone Forge Studio 2D test host. Dependency free; does not alter 3D. */
import { createServer } from 'node:http';
import { createHash, timingSafeEqual } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { generatePollinations } from './pollinations.mjs';
import { comfyAvailable, comfyReferenceAvailable, generateComfy } from './comfy.mjs';
import * as cpu from './cpu.mjs';
import { cloudflareQAProvider } from './cloudflare-qa.mjs';

const MAX_JSON_BYTES = 3 * 1024 ** 2;
const MAX_REFERENCE_BYTES = 2 * 1024 ** 2;
const MAX_IMAGE_BYTES = 16 * 1024 ** 2;
const LOOPBACK = new Set(['127.0.0.1', '::1', 'localhost']);
const STATIC = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/index.html', ['index.html', 'text/html; charset=utf-8']],
  ['/app.mjs', ['app.mjs', 'text/javascript; charset=utf-8']],
  ['/style.css', ['style.css', 'text/css; charset=utf-8']],
  ['/assets.mjs', ['assets.mjs', 'text/javascript; charset=utf-8']],
]);
const SECURITY_HEADERS = {
  'Cache-Control': 'no-store',
  'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer',
  'Cross-Origin-Resource-Policy': 'same-origin',
};
class HttpError extends Error {
  constructor(status, message, retryAfter, code) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
    this.code = code;
  }
}
function sha(s) { return createHash('sha256').update(s, 'utf8').digest(); }

function configuration(env) {
  const bind = env.FORGE2D_HOST || '127.0.0.1';
  let origin;
  try { if (env.FORGE2D_PUBLIC_ORIGIN) origin = new URL(env.FORGE2D_PUBLIC_ORIGIN); } catch { throw new Error('FORGE2D_PUBLIC_ORIGIN geçersiz.'); }
  if (origin && (origin.protocol !== 'https:' || origin.username || origin.password || origin.pathname !== '/' || origin.search || origin.hash)) {
    throw new Error('FORGE2D_PUBLIC_ORIGIN yalnız HTTPS origin olmalı (yol/kimlik bilgisi yok).');
  }
  const password = env.FORGE2D_PASSWORD || '';
  if ((!LOOPBACK.has(bind) || origin) && (!origin || password.length < 20)) {
    throw new Error('Dış erişim için HTTPS ters vekili, FORGE2D_PUBLIC_ORIGIN ve en az 20 karakterli FORGE2D_PASSWORD gerekir.');
  }
  if (password && (password.length < 20 || /[\0-\x1F\x7F]/.test(password))) {
    throw new Error('FORGE2D_PASSWORD en az 20 karakter ve kontrol karakteri içermemeli.');
  }
  return { bind, origin, authDigest: password ? sha('forge:' + password) : null };
}

function authorized(req, digest) {
  if (!digest) return true;
  const m = /^Basic ([A-Za-z\d+/]+={0,2})$/i.exec(req.headers.authorization || '');
  if (!m || m[1].length > 4096) return false;
  return timingSafeEqual(sha(Buffer.from(m[1], 'base64').toString('utf8')), digest);
}
function expectedOrigin(req, publicOrigin) {
  const host = req.headers.host || '';
  if (publicOrigin) return host === publicOrigin.host ? publicOrigin.origin : '';
  if (!/^(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]{1,5})?$/.test(host)) return '';
  try {
    const url = new URL('http://' + host);
    return Number(url.port || 80) === req.socket.localPort ? url.origin : '';
  } catch { return ''; }
}
function response(res, status, body, contentType, extra = {}) {
  res.writeHead(status, { ...SECURITY_HEADERS, ...extra, 'Content-Type': contentType, 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}
function json(res, status, value, extra) {
  response(res, status, JSON.stringify(value), 'application/json; charset=utf-8', extra);
}
function parseRequest(req) {
  if ((req.headers['content-type'] || '').split(';', 1)[0].trim().toLowerCase() !== 'application/json' ||
      req.headers['content-encoding'] && req.headers['content-encoding'] !== 'identity') {
    throw new HttpError(415, 'İstek JSON olmalı.');
  }
  const declared = req.headers['content-length'];
  if (declared && Number(declared) > MAX_JSON_BYTES) throw new HttpError(413, 'İstek fazla büyük.');
  return new Promise((resolve, reject) => {
    const parts = [];
    let total = 0;
    req.on('data', chunk => {
      total += chunk.length;
      if (total > MAX_JSON_BYTES) {
        parts.length = 0;
        reject(new HttpError(413, 'İstek fazla büyük.'));
        return;
      }
      parts.push(chunk);
    });
    req.on('end', () => {
      if (total > MAX_JSON_BYTES) return;
      try {
        const body = JSON.parse(Buffer.concat(parts).toString('utf8'));
        if (!body || Object.getPrototypeOf(body) !== Object.prototype) throw new Error('not a plain object');
        resolve(body);
      } catch { reject(new HttpError(400, 'Geçersiz JSON.')); }
    });
    req.on('aborted', () => reject(new HttpError(400, 'İstek kesildi.')));
    req.on('error', () => reject(new HttpError(400, 'İstek okunamadı.')));
  });
}
// Parse bounded format framing/dimensions before handing data to a browser.
function imageInfo(buf) {
  const info = (mime, width, height) =>
    width > 0 && height > 0 && width <= 4096 && height <= 4096 ? { mime, width, height } : null;
  if (buf.length >= 45
    && buf.subarray(0, 8).equals(Buffer.from([137,80,78,71,13,10,26,10]))
    && buf.readUInt32BE(8) === 13 && buf.toString('ascii', 12, 16) === 'IHDR'
    && buf.toString('ascii', buf.length - 8, buf.length - 4) === 'IEND') {
    return info('image/png', buf.readUInt32BE(16), buf.readUInt32BE(20));
  }
  if (buf.length >= 32 && buf[0] === 255 && buf[1] === 216 && buf[2] === 255
    && buf.at(-2) === 255 && buf.at(-1) === 217) {
    for (let offset = 2; offset + 4 < buf.length;) {
      if (buf[offset++] !== 0xff) return null;
      while (buf[offset] === 0xff) offset++;
      if (offset + 3 >= buf.length) return null;
      const marker = buf[offset++];
      if (marker === 0xda || marker === 0xd9) return null;
      const len = buf.readUInt16BE(offset);
      if (len < 2 || offset + len > buf.length) return null;
      if ([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker) && len >= 8) {
        return info('image/jpeg', buf.readUInt16BE(offset + 5), buf.readUInt16BE(offset + 3));
      }
      offset += len;
    }
  }
  if (buf.length >= 30 && buf.toString('ascii', 0, 4) === 'RIFF' && buf.toString('ascii', 8, 12) === 'WEBP'
    && buf.readUInt32LE(4) + 8 === buf.length && buf.readUInt32LE(16) + 20 <= buf.length) {
    const kind = buf.toString('ascii', 12, 16);
    if (kind === 'VP8X' && buf.readUInt32LE(16) === 10) return info('image/webp', buf.readUIntLE(24, 3) + 1, buf.readUIntLE(27, 3) + 1);
    if (kind === 'VP8L' && buf[20] === 0x2f) {
      const packed = buf.readUInt32LE(21);
      return info('image/webp', (packed & 16383) + 1, (packed >>> 14 & 16383) + 1);
    }
    if (kind === 'VP8 ' && buf[23] === 0x9d && buf[24] === 0x01 && buf[25] === 0x2a) {
      return info('image/webp', buf.readUInt16LE(26) & 16383, buf.readUInt16LE(28) & 16383);
    }
  }
  return null;
}
function referenceOkay(data) {
  if (typeof data !== 'string' || data.length > Math.ceil(MAX_REFERENCE_BYTES * 4 / 3) + 64) return false;
  const m = /^data:(image\/(?:png|jpeg|webp));base64,([A-Za-z0-9+/]+={0,2})$/.exec(data);
  if (!m) return false;
  const bytes = Buffer.from(m[2], 'base64');
  const meta = imageInfo(bytes);
  return bytes.toString('base64') === m[2] && bytes.length <= MAX_REFERENCE_BYTES && meta?.mime === m[1] && meta.width * meta.height <= 8_388_608;
}
function providerDefinitions(env) {
  const providers = [
    {
      id: 'pollinations', label: 'Pollinations Classic', available: env.POLLINATIONS_MODE === 'classic-free',
      reason: 'Sunucuda ücretsiz Classic modu etkin değil.',
      verifiedFree: env.POLLINATIONS_MODE === 'classic-free',
      models: [{ id: 'sana', label: 'Sana', verifiedFree: env.POLLINATIONS_MODE === 'classic-free' }], reference: false, seed: false, minSide: 128, step: 8, maxSide: 768, maxPixels: 589824, waitSeconds: 46,
      generate: generatePollinations,
    },
    {
      id: 'comfy', label: 'ComfyUI (kendi sunucun)', available: comfyAvailable(env),
      reason: 'ComfyUI sunucusu ve yerel model yapılandırılmadı.',
      models: [{ id: 'sdxl', label: 'SDXL (sunucu modeli)' }], reference: comfyReferenceAvailable(env), seed: true, minSide: 256, step: 64, maxSide: 1536, maxPixels: 1572864, waitSeconds: 2,
      generate: generateComfy,
    },
  ];
  if (env.FORGE2D_CPU_VERIFIED === '1' && cpu.cpuModel?.id === 'tiny-sd-cpu' && cpu.cpuAvailable(env)) {
    providers.push({
      id: 'cpu', label: 'Yerel CPU (kendi sunucun)', available: true, verifiedFree: true,
      reason: '', models: [{ id: cpu.cpuModel.id, label: cpu.cpuModel.label, verifiedFree: true }],
      reference: false, seed: true, maxSeed: 2147483647, minSide: 256, step: 8, maxSide: 512, maxPixels: 262144,
      waitSeconds: 2, generate: cpu.generateCpu,
    });
  }
  providers.push(cloudflareQAProvider(env, { localOnly: LOOPBACK.has(env.FORGE2D_HOST || '127.0.0.1') && !env.FORGE2D_PUBLIC_ORIGIN, inspectImage: imageInfo }));
  return providers;
}
function publicCapabilities(providers) {
  return providers.map(({ id, label, available, reason, models, reference, seed, minSide, step, maxSide, maxPixels, waitSeconds, verifiedFree, maxSeed, manualOnly, exactSize }) => ({
    id, label, available, reason: available ? '' : reason, models, reference, seed, minSide, step, maxSide, maxPixels, waitSeconds, maxSeed, ...(manualOnly ? { manualOnly: true, exactSize } : {}), verifiedFree: verifiedFree === true && available === true,
  }));
}
function generationInput(body, provider) {
  const { prompt, width, height, seed, model, reference } = body;
  const keys = new Set(['provider', 'prompt', 'width', 'height', 'seed', 'model', 'reference']);
  if (Object.keys(body).some(key => !keys.has(key))) throw new HttpError(400, 'Bilinmeyen üretim alanı.');
  if (typeof prompt !== 'string' || !prompt.trim() || Buffer.byteLength(prompt, 'utf8') > 1600 || /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/.test(prompt)) {
    throw new HttpError(400, 'Komut boş, geçersiz veya fazla uzun (en çok 1600 UTF-8 bayt).');
  }
  if (![width, height].every(x => Number.isInteger(x) && x >= (provider.minSide || 128) && x <= provider.maxSide && x % (provider.step || 8) === 0) || width * height > (provider.maxPixels || provider.maxSide ** 2)) {
    throw new HttpError(400, 'Geçersiz çözünürlük: kenarlar motorun adım ve piksel sınırları içinde olmalı.');
  }
  if (provider.exactSize && (width !== provider.exactSize[0] || height !== provider.exactSize[1])) throw new HttpError(400, 'Bu test motoru yalnız 512 × 768 px kullanır.');
  if (seed !== undefined && seed !== null && (provider.seed === false || !Number.isInteger(seed) || seed < 0 || seed > (provider.maxSeed ?? 0xffffffff))) {
    throw new HttpError(400, 'Tohum desteklenmiyor veya motorun tam sayı sınırı dışında.');
  }
  if (!provider.models.some(entry => entry.id === model)) throw new HttpError(400, 'Bu model etkin motorla kullanılamıyor.');
  if (reference !== undefined && reference !== null && (!provider.reference || !referenceOkay(reference))) {
    throw new HttpError(400, 'Bu motor referansı desteklemiyor veya dosya geçersiz.');
  }
  return { prompt: prompt.trim().replace(/[\t\n\r]+/g, ' '), width, height, seed: seed ?? undefined, model, reference: reference ?? undefined };
}
function externalError(err) {
  const status = Number(err?.status);
  const retryValue = Number(err?.retryAfterSeconds ?? err?.retryAfter);
  const retry = Number.isFinite(retryValue) && retryValue > 0 ? Math.max(1, Math.min(86400, Math.ceil(retryValue))) : 0;
  const map = {
    400: 'Motor bu parametreleri kabul etmedi.',
    401: 'Motorun sunucu yetkisi geçersiz veya eksik.',
    402: 'Ücretsiz üretim hakkı kullanılabilir değil. Ücretli işlem başlatılmadı.',
    403: 'Motor bu üretime izin vermedi.',
    429: 'Motorun ücretsiz kotası doldu veya bekleme süresi sürüyor.',
    503: 'Motor şu anda kullanılabilir değil.',
    504: 'Üretim zaman aşımına uğradı.',
  };
  return new HttpError(map[status] ? status : 502, map[status] || 'Motor doğrulanabilir bir görsel döndürmedi.', retry, status === 429 ? 'PROVIDER_RATE_LIMIT' : undefined);
}

/** opts.providers is an explicit in-process test seam; no HTTP request controls it. */
export function createForge2DServer({ env = process.env, providers = providerDefinitions(env), now = Date.now, timeoutMs = 125_000 } = {}) {
  const cfg = configuration(env);
  let busy = false;
  const nextStart = new Map();
  const server = createServer(async (req, res) => {
    try {
      const origin = expectedOrigin(req, cfg.origin);
      if (!origin) throw new HttpError(400, 'Geçersiz sunucu adresi.');
      if (!authorized(req, cfg.authDigest)) return json(res, 401, { error: 'Forge Studio erişimi gerekli.' }, { 'WWW-Authenticate': 'Basic realm="Forge Studio 2D", charset="UTF-8"' });
      const target = req.url;
      if (!target || !target.startsWith('/') || target.includes('?') || target.includes('#') || target.startsWith('//')) throw new HttpError(404, 'Sayfa bulunamadı.');
      if (req.method === 'GET' && target === '/api/capabilities') {
        return json(res, 200, { providers: publicCapabilities(providers) });
      }
      if (target !== '/api/generate') {
        const file = STATIC.get(target);
        if (!file) throw new HttpError(404, 'Sayfa bulunamadı.');
        if (req.method !== 'GET') throw new HttpError(405, 'Bu yolda yalnız GET kullanılabilir.');
        let bytes;
        try { bytes = await readFile(new URL('public/' + file[0], import.meta.url)); }
        catch (err) { if (err?.code === 'ENOENT') throw new HttpError(404, 'Arayüz dosyası bulunamadı.'); throw err; }
        return response(res, 200, bytes, file[1]);
      }
      if (req.method !== 'POST') throw new HttpError(405, 'Bu yolda yalnız POST kullanılabilir.');
      if (req.headers.origin !== origin || req.headers['sec-fetch-site'] && req.headers['sec-fetch-site'] !== 'same-origin') {
        throw new HttpError(403, 'Yalnız aynı Forge Studio sayfası üretim isteği gönderebilir.');
      }
      const input = await parseRequest(req);
      const provider = providers.find(p => p.id === input.provider);
      if (!provider) throw new HttpError(400, 'Geçersiz üretim motoru.');
      if (provider.manualOnly && (!LOOPBACK.has(req.socket.remoteAddress) || !LOOPBACK.has(req.socket.localAddress) || cfg.origin)) throw new HttpError(403, 'Bu deneme yalnız yerel bağlantıda kullanılabilir.');
      if (!provider.available) throw new HttpError(503, provider.reason || 'Bu motor etkin değil.');
      const parameters = generationInput(input, provider);
      const wait = Math.ceil(((nextStart.get(provider.id) || 0) - now()) / 1000);
      if (busy || wait > 0) throw new HttpError(429, busy ? 'Başka bir görsel üretiliyor.' : 'Motorun bekleme süresi dolmadı.', Math.max(wait, 1), busy ? 'BUSY' : provider.manualOnly ? 'QA_COOLDOWN' : 'QUOTA_EXHAUSTED_PRE_ACCEPTANCE');
      busy = true;
      nextStart.set(provider.id, now() + provider.waitSeconds * 1000);
      const controller = new AbortController();
      const disconnect = () => {
        if (!res.writableFinished) {
          // A remote Comfy queue may continue after local cancellation. Don't
          // spin up another job immediately; never interrupt other users' queue.
          if (provider.id === 'comfy') nextStart.set(provider.id, Math.max(nextStart.get(provider.id), now() + timeoutMs));
          controller.abort();
        }
      };
      res.once('close', disconnect);
      let timer;
      try {
        const deadline = new Promise((_, reject) => {
          timer = setTimeout(() => {
            reject(new HttpError(504, 'Üretim zaman aşımına uğradı.'));
            controller.abort();
          }, timeoutMs);
          timer.unref();
        });
        let output;
        try {
          output = await Promise.race([deadline, provider.generate({ ...parameters, signal: controller.signal }, env)]);
        } catch (err) {
          const safe = externalError(err);
          const retryMs = Math.max(safe.retryAfter * 1000 || 0, provider.id === 'comfy' && safe.status === 504 ? timeoutMs : 0);
          if (retryMs) nextStart.set(provider.id, Math.max(nextStart.get(provider.id), now() + retryMs));
          throw safe;
        }
        if (!(output?.bytes instanceof Uint8Array) || output.bytes.byteLength > MAX_IMAGE_BYTES) throw new HttpError(502, 'Motor doğrulanabilir bir görsel döndürmedi.');
        const bytes = Buffer.from(output.bytes);
        const meta = imageInfo(bytes);
        if (!meta || meta.mime !== output.mime) throw new HttpError(502, 'Motor doğrulanabilir bir görsel döndürmedi.');
        // Native providers can return a proportional resize, but a 1px
        // placeholder or unrelated aspect ratio is not a successful result.
        if (provider.exactSize && (meta.width !== parameters.width || meta.height !== parameters.height)) throw new HttpError(502, 'Deneme motoru tam 512 × 768 dosya döndürmedi.');
        const sx = meta.width / parameters.width, sy = meta.height / parameters.height;
        if (Math.min(meta.width, meta.height) < 128 || Math.min(sx, sy) < 0.5 ||
            Math.max(sx, sy) > 2 || Math.max(sx, sy) / Math.min(sx, sy) > 1.25) {
          throw new HttpError(502, 'Motor istenen boyutlarla uyumlu bir görsel döndürmedi.');
        }
        if (!res.destroyed) response(res, 200, bytes, output.mime, { 'X-Forge2D-Provider': provider.id, 'X-Forge2D-Width': String(meta.width), 'X-Forge2D-Height': String(meta.height), 'X-Forge2D-Requested-Width': String(parameters.width), 'X-Forge2D-Requested-Height': String(parameters.height) });
      } finally {
        clearTimeout(timer);
        res.off('close', disconnect);
        busy = false;
      }
    } catch (err) {
      if (res.headersSent || res.destroyed) return;
      const safe = err instanceof HttpError ? err : new HttpError(500, 'İstek tamamlanamadı.');
      json(res, safe.status, { error: safe.message, ...(safe.code ? { code: safe.code } : {}), ...(safe.code === 'QUOTA_EXHAUSTED_PRE_ACCEPTANCE' ? { fallbackAllowed: true } : {}) }, safe.retryAfter ? { 'Retry-After': safe.retryAfter } : {});
    }
  });
  server.headersTimeout = 10_000;
  server.requestTimeout = 20_000;
  return { server, bind: cfg.bind };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { server, bind } = createForge2DServer();
  const port = Number(process.env.PORT || process.env.FORGE2D_PORT || 8765);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Geçersiz port.');
  server.listen(port, bind, () => console.log('Forge Studio 2D dinliyor (ayrı süreç).'));
}
