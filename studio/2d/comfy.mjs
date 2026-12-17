// Stock-node SDXL on an owner-operated, authenticated, single-tenant ComfyUI host.
// This is not a Kaggle service connector; do not expose ComfyUI directly to the internet.
const PNG = [137, 80, 78, 71, 13, 10, 26, 10];
const MAX_IMAGE = 12 * 1024 * 1024;
const MAX_JSON = 256 * 1024;
export class ComfyError extends Error {
  constructor(status, message) { super(message); this.name = 'ComfyError'; this.status = status; }
}
function config(env) {
  if (env?.COMFY_ENABLED !== '1') throw new ComfyError(503, 'ComfyUI motoru etkin değil.');
  let url;
  try { url = new URL(env.COMFY_BASE_URL); } catch { throw new ComfyError(503, 'ComfyUI sunucusu ayarlanmamış.'); }
  const loopback = ['127.0.0.1', '[::1]'].includes(url.hostname);
  if (url.username || url.password || url.search || url.hash || url.pathname !== '/' ||
      (url.protocol !== 'https:' && !(url.protocol === 'http:' && loopback))) {
    throw new ComfyError(503, 'ComfyUI için yalnızca güvenilir sunucu kökü kullanılabilir.');
  }
  const token = env.COMFY_API_TOKEN;
  const checkpoint = env.COMFY_CHECKPOINT;
  if (typeof token !== 'string' || !/^[A-Za-z0-9._~+=!/-]{24,512}$/.test(token) ||
      typeof checkpoint !== 'string' || !/^[A-Za-z0-9_.-]{1,100}\.safetensors$/.test(checkpoint)) {
    throw new ComfyError(503, 'ComfyUI erişimi ve SDXL model dosyası ayarlanmamış.');
  }
  const raw = Number(env.COMFY_TIMEOUT_MS ?? 90000);
  const timeout = Number.isFinite(raw) ? Math.floor(Math.max(5000, Math.min(raw, 120000))) : 90000;
  return { url, token, checkpoint, timeout };
}
export function comfyAvailable(env) {
  try { config(env); return true; } catch { return false; }
}
export function comfyReferenceAvailable(env) {
  return env?.COMFY_IMG2IMG === '1' && comfyAvailable(env);
}
const MAX_REFERENCE = 2 * 1024 * 1024;
function readReference(reference) {
  const invalid = () => { throw new ComfyError(400, 'Geçerli bir PNG/JPEG/WebP referansı gönder (en fazla 2 MiB).'); };
  if (typeof reference !== 'string' || reference.length > Math.ceil(MAX_REFERENCE * 4 / 3) + 64) invalid();
  const m = /^data:image\/(png|jpeg|webp);base64,([A-Za-z0-9+/]+={0,2})$/.exec(reference);
  if (!m) invalid();
  let raw;
  try { raw = atob(m[2]); } catch { invalid(); }
  if (raw.length > MAX_REFERENCE || btoa(raw) !== m[2]) invalid();
  const bytes = Uint8Array.from(raw, x => x.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  let w = 0, h = 0;
  if (m[1] === 'png' && bytes.length > 44 && PNG.every((x,i) => bytes[i] === x) &&
      view.getUint32(8) === 13 && view.getUint32(12) === 0x49484452 && completePng(view)) {
    w = view.getUint32(16); h = view.getUint32(20);
  } else if (m[1] === 'jpeg' && bytes.length > 31 && bytes[0] === 255 && bytes[1] === 216 && view.getUint16(bytes.length-2) === 0xffd9) {
    for (let k = 2; k + 4 < bytes.length;) {
      if (bytes[k++] !== 255) break;
      while (bytes[k] === 255) k++;
      if (k + 3 >= bytes.length) break;
      const marker = bytes[k++], len = view.getUint16(k);
      if (marker === 0xda || marker === 0xd9 || len < 2 || k + len > bytes.length) break;
      if ([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker) && len >= 8) {
        h = view.getUint16(k+3); w = view.getUint16(k+5); break;
      }
      k += len;
    }
  } else if (m[1] === 'webp' && bytes.length >= 30 && raw.slice(0,4) === 'RIFF' && raw.slice(8,12) === 'WEBP' &&
      view.getUint32(4,true) + 8 === bytes.length && view.getUint32(16,true) + 20 <= bytes.length) {
    if (raw.slice(12,16) === 'VP8X' && view.getUint32(16,true) === 10 && !(bytes[20] & 2)) {
      w = 1 + (bytes[24] | bytes[25]<<8 | bytes[26]<<16);
      h = 1 + (bytes[27] | bytes[28]<<8 | bytes[29]<<16);
    } else if (raw.slice(12,16) === 'VP8L' && bytes[20] === 47) {
      const p = view.getUint32(21,true); w = 1 + (p & 16383); h = 1 + (p >>> 14 & 16383);
    } else if (raw.slice(12,16) === 'VP8 ' && bytes[23] === 157 && bytes[24] === 1 && bytes[25] === 42) {
      w = view.getUint16(26,true) & 16383; h = view.getUint16(28,true) & 16383;
    }
  }
  if (w < 1 || h < 1 || w > 4096 || h > 4096 || w*h > 8388608) invalid();
  return { bytes, mime: 'image/' + m[1], extension: m[1] };
}
function integerSize(n) { return Number.isInteger(n) && n >= 256 && n <= 1536 && n % 64 === 0; }
async function readBounded(response, limit) {
  const size = Number(response.headers.get('content-length') ?? 0);
  if (size > limit || !response.body) {
    await response.body?.cancel().catch(() => {});
    throw new ComfyError(502, 'ComfyUI yanıtı geçersiz veya çok büyük.');
  }
  const reader = response.body.getReader(), chunks = [];
  let len = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      len += value.byteLength;
      if (len > limit) { await reader.cancel(); throw new ComfyError(502, 'ComfyUI yanıtı çok büyük.'); }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  const bytes = new Uint8Array(len); let off = 0;
  for (const part of chunks) { bytes.set(part, off); off += part.byteLength; }
  return bytes;
}
async function decodeJson(response) {
  try { return JSON.parse(new TextDecoder().decode(await readBounded(response, MAX_JSON))); }
  catch (e) { if (e instanceof ComfyError) throw e; throw new ComfyError(502, 'ComfyUI görev yanıtı okunamadı.'); }
}
function delay(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) { reject(signal.reason); return; }
    const onAbort = () => { clearTimeout(t); reject(signal.reason); };
    const t = setTimeout(() => { signal.removeEventListener('abort', onAbort); resolve(); }, ms);
    signal.addEventListener('abort', onAbort, { once: true });
  });
}
function makeGraph({prompt, width, height, seed}, checkpoint, prefix, referenceName) {
  const graph = {
    1: { class_type: 'CheckpointLoaderSimple', inputs: { ckpt_name: checkpoint } },
    2: { class_type: 'CLIPTextEncode', inputs: { text: prompt, clip: ['1', 1] } },
    3: { class_type: 'CLIPTextEncode', inputs: { text: 'text, signature, watermark, blurry, duplicate', clip: ['1', 1] } },
    4: { class_type: 'EmptyLatentImage', inputs: { width, height, batch_size: 1 } },
    5: { class_type: 'KSampler', inputs: { model: ['1', 0], seed, steps: 25, cfg: 6, sampler_name: 'euler', scheduler: 'normal', positive: ['2', 0], negative: ['3', 0], latent_image: ['4', 0], denoise: 1 } },
    6: { class_type: 'VAEDecode', inputs: { samples: ['5', 0], vae: ['1', 2] } },
    7: { class_type: 'SaveImage', inputs: { filename_prefix: prefix, images: ['6', 0] } },
  };
  if (referenceName) {
    graph[8] = { class_type: 'LoadImage', inputs: { image: referenceName } };
    graph[9] = { class_type: 'ImageScale', inputs: { image: ['8', 0], width, height, upscale_method: 'lanczos', crop: 'center' } };
    graph[4] = { class_type: 'VAEEncode', inputs: { pixels: ['9', 0], vae: ['1', 2] } };
    graph[5].inputs.denoise = 0.55;
  }
  return graph;
}
// Check the PNG chunk envelope without decoding/persisting the image.
function completePng(view) {
  let start = 8, count = 0, imageData = false;
  while (start + 12 <= view.byteLength && count++ < 4096) {
    const length = view.getUint32(start), type = view.getUint32(start + 4);
    const next = start + length + 12;
    if (next > view.byteLength) return false;
    if (type === 0x49444154 && length > 0) imageData = true; // IDAT
    if (type === 0x49454e44) return imageData && length === 0 && next === view.byteLength; // IEND
    start = next;
  }
  return false;
}
export async function generateComfy(input, env, fetchImpl = globalThis.fetch) {
  const c = config(env);
  const { prompt, width, height, model, reference, signal: callerSignal } = input ?? {};
  const hasReference = reference != null && reference !== '';
  if (hasReference && env.COMFY_IMG2IMG !== '1') throw new ComfyError(400, 'ComfyUI referans iş akışı etkin değil.');
  if (model != null && !['sdxl', 'auto', 'sdxl-base-1.0'].includes(model)) throw new ComfyError(400, 'ComfyUI yalnızca yapılandırılmış SDXL modelini kullanır.');
  if (typeof prompt !== 'string' || !prompt.trim() || prompt.length > 1800 ||
      !integerSize(width) || !integerSize(height) || width * height > 1572864) {
    throw new ComfyError(400, 'Komut veya SDXL çözünürlüğü geçersiz.');
  }
  const ref = hasReference ? readReference(reference) : null;
  const inputSeed = input.seed;
  if (inputSeed != null && inputSeed !== -1 && (!Number.isSafeInteger(inputSeed) || inputSeed < 0)) {
    throw new ComfyError(400, 'Tohum değeri geçersiz.');
  }
  const seed = inputSeed == null || inputSeed === -1
    ? crypto.getRandomValues(new Uint32Array(1))[0] : inputSeed;
  const id = crypto.randomUUID();
  const prefix = 'forge2d_' + id.replace(/-/g, '');
  const controller = new AbortController(), signal = controller.signal;
  const onCallerAbort = () => controller.abort(callerSignal.reason);
  if (callerSignal?.aborted) onCallerAbort();
  else callerSignal?.addEventListener('abort', onCallerAbort, { once: true });
  const timer = setTimeout(() => controller.abort(), c.timeout);
  async function request(path, init = {}) {
    if (signal.aborted) throw signal.reason;
    const response = await fetchImpl(new URL(path, c.url), {
      ...init, signal, redirect: 'error', cache: 'no-store',
      headers: { ...init.headers, Authorization: 'Bearer ' + c.token },
    });
    if (!response.ok) {
      await response.body?.cancel().catch(() => {});
      if ([403, 401].includes(response.status)) throw new ComfyError(503, 'ComfyUI erişimi kabul edilmedi.');
      if ([429, 503].includes(response.status)) throw new ComfyError(response.status, 'ComfyUI meşgul veya kullanılamıyor.');
      throw new ComfyError(502, 'ComfyUI bu isteği tamamlayamadı.');
    }
    return response;
  }
  try {
    let referenceName;
    if (ref) {
      referenceName = prefix + '_ref.' + ref.extension;
      const body = new FormData();
      body.append('image', new Blob([ref.bytes], { type: ref.mime }), referenceName);
      body.append('type', 'input');
      body.append('overwrite', 'false');
      const result = await decodeJson(await request('/upload/image', { method: 'POST', body }));
      if (result?.type !== 'input' || result.name !== referenceName || result.subfolder !== '') {
        throw new ComfyError(502, 'ComfyUI yüklenen referansı doğrulayamadı.');
      }
    }
    const queued = await decodeJson(await request('/prompt', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt: makeGraph({ prompt: prompt.trim(), width, height, seed }, c.checkpoint, prefix, referenceName) }),
    }));
    const task = queued?.prompt_id;
    if (typeof task !== 'string' || !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(task) || queued.error) {
      throw new ComfyError(502, 'ComfyUI geçerli bir görev döndürmedi.');
    }
    for (;;) {
      if (signal.aborted) throw signal.reason;
      const data = await decodeJson(await request('/history/' + task));
      const state = data?.[task];
      if (state?.status?.status_str === 'error') throw new ComfyError(502, 'ComfyUI model çalıştırması başarısız.');
      const img = state?.outputs?.['7']?.images?.[0];
      if (img) {
        if (img.type !== 'output' || img.subfolder !== '' || typeof img.filename !== 'string' ||
            !new RegExp('^' + prefix + '(?:_[0-9]+_?)?\\.png$').test(img.filename)) {
          throw new ComfyError(502, 'ComfyUI dönen görseli ona ait görevle eşleştiremedi.');
        }
        const params = new URLSearchParams({ filename: img.filename, subfolder: '', type: 'output' });
        const bytes = await readBounded(await request('/view?' + params.toString()), MAX_IMAGE);
        if (bytes.length < 33 || !PNG.every((b, i) => bytes[i] === b) ||
            new TextDecoder().decode(bytes.subarray(12, 16)) !== 'IHDR') {
          throw new ComfyError(502, 'ComfyUI gerçek PNG döndürmedi.');
        }
        const hdr = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        if (hdr.getUint32(8) !== 13 || !completePng(hdr)) throw new ComfyError(502, 'ComfyUI görseli eksik veya bozuk.');
        if (hdr.getUint32(16) !== width || hdr.getUint32(20) !== height) {
          throw new ComfyError(502, 'ComfyUI görselinin çözünürlüğü uyuşmuyor.');
        }
        return { bytes, mime: 'image/png', model: 'sdxl' };
      }
      if (state?.status?.completed) throw new ComfyError(502, 'ComfyUI görevi görsel üretmeden sona erdi.');
      await delay(1250, signal);
    }
  } catch (e) {
    if (signal.aborted) throw new ComfyError(504, 'ComfyUI yanıt süresi doldu.');
    if (e instanceof ComfyError) throw e;
    throw new ComfyError(503, 'ComfyUI sunucusuna bağlanılamadı.');
  } finally { clearTimeout(timer); callerSignal?.removeEventListener('abort', onCallerAbort); }
}
