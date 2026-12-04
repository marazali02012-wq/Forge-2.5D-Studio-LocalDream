// Forge F01 secure proxy for Cloudflare Workers (free plan). It never computes 3D:
// it authenticates the editor, stores the job state durably (KV), starts at most one
// private Kaggle CPU session per distinct image, and serves the mobile GLB that the
// session itself built and gated (triposg_kaggle_cpu_kernel.py -> mobile.glb).
//
// Bindings: KV namespace JOBS; secrets KAGGLE_JSON (preferred legacy credentials) or KAGGLE_API_TOKEN and
// FORGE_ACCESS_TOKEN; vars KAGGLE_OWNER, ALLOWED_ORIGINS, MAX_ACTIVE, MAX_NEW_PER_DAY.
//
// Safety rules mirrored from studio/cloud-ai/kaggle_provider.py:
// - CPU sessions only. No GPU or TPU is ever requested from here.
// - If the account reports paid scaling as anything but false for any
//   accelerator, or the quota cannot be read, no new job starts.
// - The job id is the SHA-256 of the image; a repeated request returns the
//   stored job and never opens a second Kaggle job. State is written before
//   any Kaggle call, and an interrupted step is reconciled, not resubmitted.
// - A model is served only if its hash, size, header and the session's own
//   gate report all check out. Nothing is substituted on failure.
import {characterScript, characterMatches, TRIPOSR_REVISION} from './animated_kernel.mjs';
import {TEMPLATE, FILES_B64} from './kernel_bundle.mjs';

const KAGGLE = 'https://api.kaggle.com/v1/';
const KERNELS = 'kernels.KernelsApiService';
const DATASETS = 'datasets.DatasetApiService';
const BLOBS = 'blobs.BlobApiService';
const ENGINE_REVISION = '2c1c516d22d58db486a058d98d31bb6177344e06';
// F01.01 intake: the same limits and Turkish texts as studio/cloud-ai/forge_image.py.
// The Worker checks what the file header shows; the Kaggle session decodes the
// whole image with forge_image.py (truncated, fully transparent, single colour).
const MAX_IMAGE = 5 * 1024 * 1024;
const MAX_PIXELS = 12_000_000;
const MIN_SIDE = 64;
const INTAKE = {
  size: "Görsel boş veya 5 MiB'tan büyük.",
  format: 'Yalnız PNG, JPEG veya WebP kabul ediliyor.',
  type_mismatch: 'Dosya türü bildirilen türle uyuşmuyor.',
  animated: 'Hareketli görsel kabul edilmiyor; tek kare yükleyin.',
  pixels: 'Görsel en fazla 12 megapiksel olabilir.',
  corrupt: 'Görsel dosyası bozuk veya eksik.',
  too_small: `Görselin kısa kenarı en az ${MIN_SIDE} piksel olmalı.`,
};
const MAX_MODEL = 8_000_000;
const STATES = ['QUEUED', 'RUNNING', 'COMPLETE', 'ERROR', 'CANCEL_REQUESTED', 'CANCEL_ACKNOWLEDGED', 'NEW_SCRIPT'];
const MESSAGES = {
  dataset: 'Görsel özel Kaggle veri kümesine yüklendi, hazırlanıyor.',
  submitted: 'Kaggle işi kabul etti. CPU oturumu bekleniyor.',
  running: 'Kaggle CPU oturumu çalışıyor (kurulum, üretim veya doğrulama).',
  verifying: 'Üretim bitti, mobil model doğrulanıyor.',
  ready: 'Mobil model hazır.',
  rejected: 'Üretim bitti ama mobil kalite kapısı geçmedi; model teslim edilmedi.',
  error: 'İş başarısız oldu.',
};

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

class IntakeError extends HttpError {
  constructor(code) { super(code === 'size' ? 413 : code === 'format' ? 415 : 400, INTAKE[code]); this.code = code; }
}

const hex = buffer => [...new Uint8Array(buffer)].map(b => b.toString(16).padStart(2, '0')).join('');
const sha256 = async data => hex(await crypto.subtle.digest('SHA-256', data));

// The access key travels in an HTTP header, which carries only ASCII; a key with any
// other character (the first deployment's key had a Turkish letter) can never match.
const KEY_FORMAT = /^[A-Za-z0-9._~-]{32,256}$/;

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

// KV has no transactions. A short claim (write a random nonce, wait, read it back) lets
// only one of several simultaneous requests in a location continue; the loser stops.
// KV is eventually consistent between locations (up to ~60 s), so this narrows the
// window rather than closing it; MAX_ACTIVE=1 and the Kaggle-side existence check
// before every submit remain the other guards.
async function claim(env, key) {
  // Every job request inside the singleton coordinator is already serialized.
  if (env.COORDINATED === true) return async () => {};
  if (await env.JOBS.get('claim:' + key)) return null;
  const nonce = crypto.randomUUID();
  await env.JOBS.put('claim:' + key, nonce, {expirationTtl: 60});
  await sleep(Number(env.CLAIM_WAIT_MS || 1000));
  if (await env.JOBS.get('claim:' + key) !== nonce) return null;
  return () => env.JOBS.delete('claim:' + key);
}

async function sameSecret(given, expected) {
  if (!given || !expected || expected.length < 32) return false;
  const [a, b] = await Promise.all([given, expected].map(s => crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))));
  const x = new Uint8Array(a), y = new Uint8Array(b);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

function imageType(bytes) {
  const b = new Uint8Array(bytes.slice(0, 12));
  if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return ['png', 'image/png'];
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return ['jpg', 'image/jpeg'];
  const text = String.fromCharCode(...b);
  if (text.startsWith('RIFF') && text.slice(8, 12) === 'WEBP') return ['webp', 'image/webp'];
  return null;
}

const ascii = (b, start, end) => String.fromCharCode(...b.subarray(start, end));

// Width, height and animation from the PNG / JPEG / WebP header (no decoding).
function imageHeader(bytes) {
  const b = new Uint8Array(bytes), v = new DataView(bytes);
  let width = 0, height = 0, animated = false;
  if (b[0] === 0x89) {
    if (b.length < 33 || ascii(b, 12, 16) !== 'IHDR') return null;
    width = v.getUint32(16);
    height = v.getUint32(20);
    for (let p = 8; p + 8 <= b.length;) {          // APNG announces itself before the first IDAT
      const type = ascii(b, p + 4, p + 8);
      if (type === 'acTL') { animated = true; break; }
      if (type === 'IDAT' || type === 'IEND') break;
      p += 12 + v.getUint32(p);
    }
  } else if (b[0] === 0xff) {
    for (let p = 2; p + 9 < b.length;) {
      if (b[p] !== 0xff) return null;
      const marker = b[p + 1];
      if (marker === 0xff) { p += 1; continue; }
      if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd8)) { p += 2; continue; }
      if (marker === 0xd9 || marker === 0xda) return null;   // no frame header before the scan
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        height = v.getUint16(p + 5);
        width = v.getUint16(p + 7);
        break;
      }
      p += 2 + v.getUint16(p + 2);
    }
  } else {
    const chunk = ascii(b, 12, 16);
    if (chunk === 'VP8 ' && b.length >= 30) {
      width = v.getUint16(26, true) & 0x3fff;
      height = v.getUint16(28, true) & 0x3fff;
    } else if (chunk === 'VP8L' && b.length >= 25) {
      const bits = v.getUint32(21, true);
      width = (bits & 0x3fff) + 1;
      height = ((bits >>> 14) & 0x3fff) + 1;
    } else if (chunk === 'VP8X' && b.length >= 30) {
      animated = (b[20] & 0x02) !== 0;
      width = 1 + (b[24] | b[25] << 8 | b[26] << 16);
      height = 1 + (b[27] | b[28] << 8 | b[29] << 16);
    }
  }
  return width && height ? {width, height, animated} : null;
}

// Same order as forge_image.inspect; returns the [suffix, media] pair.
function checkImage(bytes, declared) {
  if (!bytes.byteLength || bytes.byteLength > MAX_IMAGE) throw new IntakeError('size');
  const kind = imageType(bytes);
  if (!kind) throw new IntakeError('format');
  if (['image/png', 'image/jpeg', 'image/webp'].includes(declared) && declared !== kind[1]) {
    throw new IntakeError('type_mismatch');
  }
  const header = imageHeader(bytes);
  if (header?.animated) throw new IntakeError('animated');
  if (header && header.width * header.height > MAX_PIXELS) throw new IntakeError('pixels');
  if (!header) throw new IntakeError('corrupt');
  if (Math.min(header.width, header.height) < MIN_SIDE) throw new IntakeError('too_small');
  return kind;
}

function allowedHost(url, hosts, suffixes) {
  const u = new URL(url);
  return u.protocol === 'https:' && !u.username && !u.password && (u.port === '' || u.port === '443')
    && (hosts.includes(u.hostname) || suffixes.some(s => u.hostname.endsWith(s)));
}

export class Kaggle {
  constructor(env, fetcher = fetch) {
    if (!/^[\w-]+$/.test(env.KAGGLE_OWNER || '')) throw new HttpError(503, 'Kaggle sunucu ayarı eksik');
    this.owner = env.KAGGLE_OWNER;
    if (env.KAGGLE_JSON) {
      let credential;
      try { credential = JSON.parse(env.KAGGLE_JSON); } catch { throw new HttpError(503, 'Kaggle JSON ayarı geçersiz'); }
      if (!credential || credential.username !== this.owner || typeof credential.key !== 'string' ||
          !/^[!-~]+$/.test(credential.key)) throw new HttpError(503, 'Kaggle JSON ayarı geçersiz');
      this.authorization = 'Basic ' + btoa(credential.username + ':' + credential.key);
    } else {
      if (!/^KGAT_[!-~]+$/.test(env.KAGGLE_API_TOKEN || '')) throw new HttpError(503, 'Kaggle sunucu ayarı eksik');
      this.authorization = 'Bearer ' + env.KAGGLE_API_TOKEN;
    }
    // Workers native fetch must not be called with the Kaggle instance as receiver.
    // Use the platform global explicitly; injected test fetchers remain plain functions.
    this.fetch = (...args) => fetcher === globalThis.fetch ? globalThis.fetch(...args) : fetcher(...args);
  }

  async rpc(service, method, body) {
    let response;
    try {
      response = await this.fetch(KAGGLE + service + '/' + method, {
        method: 'POST', redirect: 'manual',
        headers: {Authorization: this.authorization, 'Content-Type': 'application/json', Accept: 'application/json', 'User-Agent': 'ForgeStudioDiagnostics/1.0'},
        body: JSON.stringify(body),
      });
    } catch {
      const error = new HttpError(502, 'Kaggle bağlantısı kurulamadı');
      error.kaggleStage = 'fetch_failed';
      throw error;
    }
    let data;
    try { data = JSON.parse(await response.text()); } catch {
      const error = new HttpError(502, 'Kaggle yanıtı okunamadı');
      error.kaggleStatus = response.status;
      error.kaggleStage = 'non_json';
      throw error;
    }
    if (!response.ok || !data || typeof data !== 'object' || Array.isArray(data) || data.error || data.errorMessage || (typeof data.code === 'number' && data.code >= 400)) {
      const error = new HttpError(502, 'Kaggle isteği reddetti');
      error.kaggleStatus = response.status;
      error.kaggleStage = 'api_rejected';
      throw error;
    }
    return data;
  }

  // CPU only. Explicit paid scaling (anything but false) or an unreadable quota stops new jobs.
  // {reachable, off}: the account answered, and no accelerator reports paid scaling
  // as anything but false; an omitted GPU paid-scaling flag is unknown, not free.
  async paidScaling() {
    let quotas;
    try { quotas = await this.rpc(KERNELS, 'GetAcceleratorQuotaStatistics', {}); } catch (error) {
      return {reachable: false, off: false, status: Number.isInteger(error.kaggleStatus) ? error.kaggleStatus : null, stage: error.kaggleStage || 'unknown'};
    }
    // A successful HTTP code alone is insufficient. Require the known GPU quota schema.
    const gpu = quotas?.gpuQuota;
    if (!gpu || typeof gpu !== 'object' || !/^\d+(?:\.\d+)?s$/.test(gpu.totalTimeAllowed || '')) {
      return {reachable: true, off: false, cpu: false};
    }
    // off: every accelerator says false explicitly (an omitted flag is not a guarantee).
    // cpu: no accelerator reports paid scaling as anything but false; an omitted flag is
    // accepted for CPU sessions only. Pay-to-scale belongs to the GPU/TPU quotas and this
    // Worker never requests an accelerator (enableGpu/enableTpu false), so a CPU session
    // consumes no accelerator quota (user decision 2026-11-29: continue only where free).
    const flags = Object.values(quotas).filter(q => q && typeof q === 'object' && 'isPayToScaleEnabled' in q)
      .map(q => q.isPayToScaleEnabled);
    return {reachable: true, off: gpu.isPayToScaleEnabled === false && flags.every(f => f === false),
      cpu: flags.every(f => f === false)};
  }

  async admitCpu() {
    return (await this.paidScaling()).cpu === true;
  }

  target(slug) { return {userName: this.owner, kernelSlug: slug}; }

  async status(slug) {
    const data = await this.rpc(KERNELS, 'GetKernelSessionStatus', this.target(slug));
    const raw = 'status' in data ? data.status : 0;     // proto3 omits QUEUED (0)
    const name = typeof raw === 'number' ? STATES[raw] : String(raw).toUpperCase();
    return {QUEUED: 'queued', RUNNING: 'running', NEW_SCRIPT: 'queued', COMPLETE: 'complete',
      ERROR: 'error', CANCEL_REQUESTED: 'cancelled', CANCEL_ACKNOWLEDGED: 'cancelled'}[name] || 'unreported';
  }

  async datasetExists(slug) {
    try {
      await this.rpc(DATASETS, 'GetDatasetStatus', {ownerSlug: this.owner, datasetSlug: slug});
      return true;
    } catch (error) {
      if ([403, 404].includes(error.kaggleStatus)) return false;
      throw error;
    }
  }

  async createDataset(slug, bytes, [suffix, media]) {
    if (await this.datasetExists(slug)) return;        // idempotent: fixed slug per image
    const started = await this.rpc(BLOBS, 'StartBlobUpload', {
      type: 'DATASET', name: 'input.' + suffix, contentType: media, contentLength: bytes.byteLength,
      lastModifiedEpochSeconds: Math.floor(Date.now() / 1000),
    });
    if (typeof started.token !== 'string' || !started.token || typeof started.createUrl !== 'string') {
      throw new HttpError(502, 'Kaggle yükleme adresi alınamadı');
    }
    const u = new URL(started.createUrl);
    const gcsJson = u.hostname === 'www.googleapis.com' && u.pathname.startsWith('/upload/storage/');
    if (!gcsJson && !allowedHost(started.createUrl, ['storage.googleapis.com', 'www.kaggle.com', 'api.kaggle.com'], ['.storage.googleapis.com'])) {
      throw new HttpError(502, 'Beklenmeyen yükleme adresi');
    }
    const put = await this.fetch(started.createUrl, {
      method: 'PUT', redirect: 'manual', body: bytes,
      headers: {'Content-Type': media, 'Content-Range': `bytes 0-${bytes.byteLength - 1}/${bytes.byteLength}`},
    });
    if (!put.ok) throw new HttpError(502, 'Görsel Kaggle deposuna yüklenemedi');
    const created = await this.rpc(DATASETS, 'CreateDataset', {
      ownerSlug: this.owner, slug, title: slug, licenseName: 'unknown', isPrivate: true,
      description: 'Private Forge research input.', files: [{token: started.token}],
    });
    if (String(created.status || '').toLowerCase() !== 'ok' || created.error) {
      throw new HttpError(502, 'Kaggle veri kümesi doğrulanamadı');
    }
  }

  async datasetReady(slug) {
    const target = {ownerSlug: this.owner, datasetSlug: slug};
    const data = await this.rpc(DATASETS, 'GetDatasetStatus', target);
    if ([6, 7, 'FAILED', 'DELETED'].includes(data.status)) throw new HttpError(502, 'Kaggle veri kümesi başarısız');
    if (![5, 'READY'].includes(data.status)) return false;
    const meta = await this.rpc(DATASETS, 'GetDataset', target);
    if (meta.isPrivate !== true || meta.currentVersionNumber !== 1) throw new HttpError(502, 'Veri kümesi gizliliği doğrulanamadı');
    return true;
  }

  async notebookExists(slug) {
    const rows = (await this.rpc(KERNELS, 'ListKernels', {
      user: this.owner, search: slug, sortBy: 'DATE_CREATED', pageSize: 100})).kernels || [];
    return rows.some(row => row && row.ref === `${this.owner}/${slug}`);
  }

  async submit(slug, dataset, job, source, mode, created) {
    const text = mode === 'animated' ? characterScript(job, source, created) : `FORGE_JOB_ID=${JSON.stringify(job)}\nFORGE_IMAGE_SHA256=${JSON.stringify(job)}\n`
      + `import base64 as _forge_b64, json as _forge_json\n`
      + `FORGE_FILES=_forge_json.loads(_forge_b64.b64decode(${JSON.stringify(FILES_B64)}).decode())\n`
      + `FORGE_BF16=False\n` + TEMPLATE;
    await this.rpc(KERNELS, 'SaveKernel', {
      slug: `${this.owner}/${slug}`, newTitle: slug, text, language: 'python', kernelType: 'script',
      isPrivate: true, enableGpu: false, enableTpu: false, enableInternet: true,
      sessionTimeoutSeconds: mode === 'animated' ? 3600 : 9 * 3600, kernelExecutionType: 'SAVE_AND_RUN_ALL',
      datasetDataSources: [`${this.owner}/${dataset}`], kernelDataSources: [],
      competitionDataSources: [], modelDataSources: [],
    });
  }

  async mobileOutput(slug, job, source = job, mode = 'static') {
    const listing = await this.rpc(KERNELS, 'ListKernelSessionOutput', {...this.target(slug), versionLabel: 'v1', pageSize: 100});
    const files = Array.isArray(listing.files) ? listing.files : [];
    const pick = name => files.filter(f => f && [name, `forge-f01-auto/${name}`].includes(f.fileName));
    const download = async (name, limit) => {
      const rows = pick(name);
      if (rows.length !== 1) return null;
      if (!allowedHost(rows[0].url, ['storage.googleapis.com', 'kaggleusercontent.com'], ['.storage.googleapis.com', '.kaggleusercontent.com'])) {
        throw new HttpError(502, 'Beklenmeyen çıktı adresi');
      }
      const response = await this.fetch(rows[0].url, {redirect: 'manual'});   // signed URL: never logged or returned
      if (!response.ok) throw new HttpError(502, 'Kaggle çıktısı indirilemedi');
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength > limit) throw new HttpError(502, 'Kaggle çıktısı çok büyük');
      return bytes;
    };
    const reportBytes = await download('report.json', 256 * 1024);
    if (!reportBytes) throw new HttpError(502, 'Rapor bulunamadı');
    const report = JSON.parse(new TextDecoder().decode(reportBytes));
    if (!report || report.job_id !== job || report.original_sha256 !== source || report.engine !== (mode === 'animated' ? 'TripoSR' : 'TripoSG')
        || report.actual_inference !== true || report.model_revision !== (mode === 'animated' ? TRIPOSR_REVISION : ENGINE_REVISION)) {
      throw new HttpError(502, 'Kaggle raporu bu işe ait değil');
    }
    if (!report.mobile) return {rejected: true, gates: null, legacy: true};   // session from a template without the mobile step
    const mobile = report.mobile;
    if (mobile.gate_passed !== true) return {rejected: true, gates: mobile.gates || null};
    const model = await download('mobile.glb', MAX_MODEL);
    if (!model) throw new HttpError(502, 'Mobil model bulunamadı');
    const view = new DataView(model);
    if (model.byteLength < 28 || view.getUint32(0, true) !== 0x46546c67 || view.getUint32(4, true) !== 2
        || view.getUint32(8, true) !== model.byteLength || model.byteLength !== mobile.glb_bytes
        || await sha256(model) !== mobile.glb_sha256) {
      throw new HttpError(502, 'Mobil model bütünlük denetimi başarısız');
    }
    const summary = {triangles: mobile.triangles, vertices: mobile.vertices, sha256: mobile.glb_sha256,
      profile: mobile.profile || 'mobile'};
    if (mode === 'animated') {
      if (!characterMatches(model, mobile)) return {rejected:true, gates:{animated_glb:false}};
      const timings = report.timings || {};
      if (!['wait','setup','inference','mesh','rig','validation','total_to_kernel_output'].every(key =>
        Number.isFinite(timings[key]) && timings[key] >= 0)) return {rejected:true, gates:{timings:false}};
      Object.assign(summary, {timings, generation_seconds:report.generation_seconds, session_seconds:report.session_seconds,
        clips:mobile.clips, joints:mobile.joints, bytes:model.byteLength, khronos:{errors:0,warnings:0}});
      return {model,summary};
    }
    // Item 11: UV + baked texture, a second download. Verified like the model; a missing or bad one is
    // reported and dropped, never blocking the verified mobile model.
    let textured = null;
    const claim = mobile.textured;
    if (claim && /^[0-9a-f]{64}$/.test(String(claim.glb_sha256 || ''))) {
      try {
        const bytes = await download('textured.glb', MAX_MODEL);
        if (bytes && bytes.byteLength === claim.glb_bytes && await sha256(bytes) === claim.glb_sha256) {
          textured = bytes;
          summary.textured = {sha256: claim.glb_sha256, bytes: claim.glb_bytes};
        } else summary.textured_error = 'integrity';
      } catch {
        summary.textured_error = 'download';
      }
    }
    return {model, textured, summary};   // 'high': many-part model, high-detail delivery (user decision 2026-11-30)
  }
}

const jobKey = id => 'job:' + id;
const modelKey = id => 'model:' + id;
const texturedKey = id => 'textured:' + id;
const slugs = id => ({slug: 'forge-f01-job-' + id.slice(0, 32), dataset: 'forge-f01-input-' + id.slice(0, 32)});

async function save(env, job) {
  job.updated = new Date().toISOString();
  await env.JOBS.put(jobKey(job.id), JSON.stringify(job));
  return job;
}

function publicView(job) {
  const mode = job.mode || 'static';
  const message = mode === 'animated' && ({submitted:'Kaggle CPU sırası bekleniyor.', running:'TripoSR karakteri üretiyor.'})[job.state];
  return {id: job.id, mode, state: job.state, message: job.message || message || MESSAGES[job.state] || '',
    created: job.created, updated: job.updated, model: job.state === 'ready' ? job.summary : undefined};
}

// The legacy operator may inspect existing jobs. A user may only access their own.
function requireJobOwner(job, account) {
  if (job && account && job.owner_id !== account.user_id) throw new HttpError(404,'İş bulunamadı');
}

async function createJob(request, env, kaggle, account=null) {
  const length = Number(request.headers.get('content-length') || 0);
  if (length > MAX_IMAGE) throw new IntakeError('size');
  const bytes = await request.arrayBuffer();
  const kind = checkImage(bytes, (request.headers.get('content-type') || '').split(';')[0].trim());
  const mode = new URL(request.url).searchParams.get('mode') ?? 'static';
  if (!['animated','static'].includes(mode)) throw new HttpError(400,'Üretim türü geçersiz');
  const source = await sha256(bytes);
  const inputId = mode === 'animated' ? await sha256(new TextEncoder().encode('forge:animated:v1:' + source)) : source;
  const id = mode === 'animated' && account
    ? await sha256(new TextEncoder().encode('forge:animated:owner:v1:' + account.user_id + ':' + source))
    : inputId;
  const existing = await env.JOBS.get(jobKey(id), 'json');
  requireJobOwner(existing, account);
  // Same image: same job, never a new one. Only a job that failed before any
  // Kaggle session was requested (upload) may be started again.
  if (existing && (!(existing.state === 'error' && !existing.submitted) || (!account && existing.owner_id))) return {status: 200, body: publicView(existing)};
  // One admission at a time: the active/daily counters and the job record are read and
  // written as a unit (otherwise simultaneous requests all pass the limits).
  const release = await claim(env, 'admission');
  if (!release) {
    const raced = await env.JOBS.get(jobKey(id), 'json');
    requireJobOwner(raced, account);
    if (raced) return {status: 200, body: publicView(raced)};
    throw new HttpError(409, 'Başka bir iş şu an kaydediliyor; birkaç saniye sonra yeniden deneyin');
  }
  try {
    return await admit(env, kaggle, bytes, kind, id, inputId, source, mode, account);
  } finally {
    await release();
  }
}

async function admit(env, kaggle, bytes, kind, id, inputId, source, mode, account) {
  const again = await env.JOBS.get(jobKey(id), 'json');
  requireJobOwner(again, account);
  if (again && (!(again.state === 'error' && !again.submitted) || (!account && again.owner_id))) return {status: 200, body: publicView(again)};
  const active = (await env.JOBS.get('active', 'json')) || [];
  if (active.length >= Number(env.MAX_ACTIVE || 1)) throw new HttpError(429, 'Aynı anda en fazla birkaç iş çalışabilir; biraz sonra deneyin');
  const day = 'day:' + new Date().toISOString().slice(0, 10);
  const today = Number(await env.JOBS.get(day) || 0);
  if (today >= Number(env.MAX_NEW_PER_DAY || 0)) throw new HttpError(429, 'Günlük yeni iş sınırına ulaşıldı');
  const userDay = account ? day + ':user:' + account.user_id : null;
  const userToday = userDay ? Number(await env.JOBS.get(userDay) || 0) : 0;
  if (account && (!Number.isSafeInteger(userToday) || userToday < 0 || (account.daily_limit !== null && userToday >= account.daily_limit))) throw new HttpError(429,'Hesabının günlük üretim sınırına ulaşıldı');
  if (!await kaggle.admitCpu()) throw new HttpError(503, 'Kaggle hesabında ücretli ölçekleme kapalı olduğu doğrulanamadı; iş başlatılmadı');
  const {slug, dataset} = slugs(id);
  const job = {id, state: 'reserved', created: new Date().toISOString(), updated: new Date().toISOString(), slug, dataset, kind: kind[0], ...(mode === 'animated' ? {mode,source_sha256:source,inference_id:inputId} : {}), ...(account ? {owner_id:account.user_id} : {})};
  if (env.COORDINATED === true) {
    // Persist reservation + both counters in one atomic storage write before any upstream mutation.
    await env.JOBS.batch({[jobKey(id)]: JSON.stringify(job), active: JSON.stringify([...active,id]), [day]: String(today+1), ...(userDay ? {[userDay]:String(userToday+1)} : {})});
  } else {
    await save(env, job);
    await env.JOBS.put('active', JSON.stringify([...active,id]));
    await env.JOBS.put(day, String(today+1));
  }
  try {
    await kaggle.createDataset(dataset, bytes, kind);
    job.state = 'dataset';
  } catch (error) {
    job.message = 'Görsel yüklemesi tamamlanamadı; durum sorgusu yeniden denetleyecek.';
  }
  await save(env, job);
  return {status: 202, body: publicView(job)};
}

async function finish(env, job, state, message) {
  job.state = state;
  job.message = message;
  const active = (await env.JOBS.get('active', 'json')) || [];
  const next = JSON.stringify(active.filter(id => id !== job.id));
  if (env.COORDINATED === true) {
    job.updated = new Date().toISOString();
    await env.JOBS.batch({active: next, [jobKey(job.id)]: JSON.stringify(job)});
    return job;
  }
  await env.JOBS.put('active', next);
  return save(env, job);
}

// One idempotent step per status request; nothing long-running inside the Worker.
async function advance(env, kaggle, job) {
  if (job.state === 'reserved') {
    // Upload was interrupted: continue only if Kaggle already holds the dataset.
    if (await kaggle.datasetExists(job.dataset)) { job.state = 'dataset'; job.message = undefined; return save(env, job); }
    if (env.COORDINATED === true && Date.now() - Date.parse(job.created) < 30*60000) {
      job.message = 'Önceki yükleme belirsiz; otomatik yeniden yükleme güvenlik nedeniyle kapalı.';
      return save(env,job);
    }
    return finish(env, job, 'error', 'Görsel yüklemesi tamamlanmadı; görseli yeniden gönderin.');
  }
  if (job.state === 'dataset') {
    if (!(Number(env.MAX_NEW_PER_DAY || 0) > 0)) return job;
    if (!await kaggle.datasetReady(job.dataset)) return job;
    if (!await kaggle.notebookExists(job.slug)) {
      if (!await kaggle.admitCpu()) {                    // re-checked right before compute starts
        job.message = 'Ücretli ölçeklemenin kapalı olduğu doğrulanamadı; oturum başlatılmadı, bekleniyor.';
        return save(env, job);
      }
      // Simultaneous status polls: only the claim holder submits; the others report the
      // stored state, and the next poll finds the notebook (or the submitting record).
      const release = await claim(env, 'submit:' + job.id);
      if (!release) return job;
      try {
        const latest = await env.JOBS.get(jobKey(job.id), 'json');
        if (latest && latest.state !== 'dataset') return latest;
        if (await kaggle.notebookExists(job.slug)) { job.state = 'submitted'; return save(env, job); }
        job.state = 'submitting';
        job.submitted = true;
        job.message = undefined;
        await save(env, job);
        await kaggle.submit(job.slug, job.dataset, job.inference_id || job.id, job.source_sha256 || job.id, job.mode, job.created);
      } finally {
        await release();
      }
    }
    job.state = 'submitted';
    return save(env, job);
  }
  if (job.state === 'submitting') {
    // An earlier submit may or may not have reached Kaggle: never submit twice blindly.
    if (await kaggle.notebookExists(job.slug)) { job.state = 'submitted'; return save(env, job); }
    // A completed provider lookup still found no notebook after the maximum session and indexing grace.
    // Keep submitted=true so retries cannot duplicate a session with an ambiguous submission.
    if (Date.now() - Date.parse(job.updated) > 10*3600000 || Date.now() - Date.parse(job.created) > 12*3600000)
      return finish(env,job,'error','Gönderimden sonra Kaggle defteri bulunamadı.');
    job.message = 'Önceki gönderim belirsiz; otomatik yeniden gönderim güvenlik nedeniyle kapalı.';
    return save(env, job);
  }
  let justCompleted = false;
  if (job.state === 'submitted' || job.state === 'running') {
    const status = await kaggle.status(job.slug);
    if (status !== 'complete') {
      if (status === 'error' || status === 'cancelled') return finish(env, job, 'error', 'Kaggle oturumu hata verdi veya iptal edildi.');
      if (status === 'running' && job.state !== 'running') {
        job.state = 'running'; job.message = undefined; return save(env, job);
      }
      // A legacy static job may already have been mislabeled running while queued.
      // Recover the displayed stage without changing its identity or resubmitting.
      if (status === 'queued' && job.state === 'running') {
        job.state = 'submitted'; job.message = undefined; return save(env, job);
      }
      return job;
    }
    job.state = 'verifying';
    await save(env, job); // keep a durable retry point; never resubmit a completed kernel
    const fastDelivery = job.mode === 'animated'
      ? env.FAST_ANIMATED_DELIVERY === '1'
      : env.FAST_STATIC_DELIVERY === '1';
    if (env.COORDINATED !== true || !fastDelivery) return job;
    justCompleted = true;
  }
  if (job.state === 'verifying') {
    let result;
    try {
      result = await kaggle.mobileOutput(job.slug, job.inference_id || job.id, job.source_sha256 || job.id, job.mode);
    } catch (error) {
      // A completed notebook can briefly have no listing. Yield once from the fused poll;
      // the next request applies the original verification/error handling.
      if (justCompleted && error instanceof HttpError && error.status === 502 &&
          ['Rapor bulunamadı','Mobil model bulunamadı'].includes(error.message)) return job;
      throw error;
    }
    if (result.rejected) {
      job.gates = result.gates;
      return finish(env, job, 'rejected', result.legacy ? 'Bu oturum mobil model üretmeyen eski şablonla çalıştı; model teslim edilmedi.' : MESSAGES.rejected);
    }
    await env.JOBS.put(modelKey(job.id), result.model);
    if (result.textured) await env.JOBS.put(texturedKey(job.id), result.textured);
    job.summary = result.summary;
    return finish(env, job, 'ready', MESSAGES.ready);
  }
  return job;
}

// Read-only: KV read, Kaggle quota read (same call as admission), limits. Creates nothing.
async function health(env, kaggle) {
  let kv = false, active = [], today = 0;
  try {
    active = (await env.JOBS.get('active', 'json')) || [];
    today = Number(await env.JOBS.get('day:' + new Date().toISOString().slice(0, 10)) || 0);
    kv = true;
  } catch { kv = false; }
  const {reachable, off: paidOff, cpu: cpuAdmitted, status, stage} = await kaggle.paidScaling();
  const limits = {max_active: Number(env.MAX_ACTIVE || 1), max_new_per_day: Number(env.MAX_NEW_PER_DAY || 0),
    active: active.length, today};
  return {https: true, kv, ...(env.COORDINATED === true ? {atomic_coordinator: true} : {}), kaggle: {reachable, paid_scaling_off: paidOff, cpu_admitted: cpuAdmitted === true, ...(status ? {http_status: status} : {}), ...(stage ? {diagnostic_stage: stage} : {})}, limits,
    compute_enabled: kv && reachable && cpuAdmitted === true && limits.max_new_per_day > 0};
}

// The R70.34 editor's dialog (kaggle_jobs.js) speaks {id, status, message}; terminal
// statuses are ready, error, cancelled, timed_out. A refused (rejected) session is an error.
function editorView(job) {
  const view = publicView(job);
  const out = {id: view.id, ...(view.mode === 'animated' ? {mode:view.mode} : {}), status: job.state === 'rejected' ? 'error' : job.state, message: view.message};
  if (view.model?.timings) out.timings = view.model.timings;
  if (job.state === 'ready' && job.summary?.textured) out.textured = true;     // item 11: second download
  return out;
}

// The editor page itself, uploaded to KV by the deployment (same origin as the API, so
// the phone needs no extra host). Public: it holds no key; every API call needs one.
async function editorPage(env) {
  const html = await env.JOBS.get('site:editor');
  if (!html) throw new HttpError(404, 'Editör henüz yüklenmedi');
  return new Response(html, {headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-cache',
    'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()'}});
}

function cors(request, env) {
  const origin = request.headers.get('origin');
  const allowed = String(env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).filter(Boolean);
  allowed.push(new URL(request.url).origin);          // the editor page served by this Worker
  if (origin && !allowed.includes(origin)) throw new HttpError(403, 'Bu kaynaktan erişime izin yok');
  return origin ? {'Access-Control-Allow-Origin': origin, Vary: 'Origin',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS'} : {};
}

const json = (status, body, headers) => new Response(JSON.stringify(body), {
  status, headers: {'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers}});


// Supabase validates identity; production is separately gated and requires the coordinator.
// The Auth service validates the user token; the same JWT is subject to account RLS.
async function accountView(request, env, fetcher) {
  const token = (request.headers.get('authorization') || '').match(/^Bearer ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)$/i)?.[1];
  if (!token || token.length > 8192) throw new HttpError(401,'Geçerli kullanıcı oturumu gerekli');
  const origin = 'https://josgrvtrlgkmxtnajqbh.supabase.co';
  const key = String(env.SUPABASE_PUBLISHABLE_KEY || '');
  if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key)) throw new HttpError(503,'Hesap bağlantısı hazır değil');
  const headers = {apikey:key, Authorization:'Bearer '+token, Accept:'application/json', 'Cache-Control':'no-store'};
  const requestUpstream = (...args) => fetcher === globalThis.fetch ? globalThis.fetch(...args) : fetcher(...args);
  async function get(path) {
    const controller = new AbortController();
    const timer = setTimeout(()=>controller.abort(),10000);
    try {
      const response=await requestUpstream(origin+path,{method:'GET',headers,redirect:'manual',signal:controller.signal});
      if (response.status===401 || response.status===403) throw new HttpError(401,'Kullanıcı oturumu geçersiz');
      if (!response.ok) throw new HttpError(503,'Hesap hizmetine erişilemiyor (HTTP '+response.status+')');
      try { return await response.json(); } catch { throw new HttpError(503,'Hesap hizmetinin yanıtı okunamadı'); }
    } catch(error) {
      if (error instanceof HttpError) throw error;
      const stage=error?.name==='AbortError'?'timeout':error instanceof TypeError?'transport_type':'transport';
      throw new HttpError(503,'Hesap hizmetine erişilemiyor ('+stage+')');
    } finally {clearTimeout(timer);}
  }
  const user=await get('/auth/v1/user');
  if (!user || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(user.id||'') || user.role!=='authenticated' || user.is_anonymous===true)
    throw new HttpError(401,'Doğrulanmış kullanıcı gerekli');
  const rows=await get('/rest/v1/forge_accounts?select=user_id,generation_enabled,daily_limit&user_id=eq.'+encodeURIComponent(user.id));
  if (!Array.isArray(rows)||rows.length>1||rows.some(r=>r.user_id!==user.id || typeof r.generation_enabled!=='boolean'||!(r.daily_limit===null||(Number.isInteger(r.daily_limit)&&r.daily_limit>=0))))
    throw new HttpError(503,'Hesap kaydı doğrulanamadı');
  const row=rows[0];
  return {user_id:user.id,generation_enabled:row?.generation_enabled===true,daily_limit:row?.daily_limit??null,generation_api_ready:env.FORGE_ACCOUNT_JOBS === '1' && (env.COORDINATED === true || !!env.COORDINATOR)};
}


// HttpOnly cookies are confined to /v1/session. Only the checked same-origin bridge
// converts the session access token to a Bearer request; account entitlements still apply.
const ACCESS_COOKIE='__Secure-forge-access', REFRESH_COOKIE='__Secure-forge-refresh';
const SESSION_PATH='/v1/session';
const COOKIE_TOKEN=/^[A-Za-z0-9._~-]+$/;
function sessionCookies(request){
  const result={};
  for(const pair of (request.headers.get('Cookie')||'').split(';')){
    const i=pair.indexOf('=');
    if(i<0)continue;
    const name=pair.slice(0,i).trim(),value=pair.slice(i+1).trim();
    if(name!==ACCESS_COOKIE&&name!==REFRESH_COOKIE)continue;
    if(Object.hasOwn(result,name))throw new HttpError(400,'Oturum çerezi geçersiz');
    if(value.length<=3500&&COOKIE_TOKEN.test(value))result[name]=value;
  }
  return result;
}
function sessionReply(status,body,headers,cookies=[]){
  const response=json(status,body,headers);
  for(const [name,value,age] of cookies)response.headers.append('Set-Cookie',name+'='+value+'; Path='+SESSION_PATH+'; Secure; HttpOnly; SameSite=Strict; Max-Age='+age);
  return response;
}
const clearSession=()=>[[ACCESS_COOKIE,'',0],[REFRESH_COOKIE,'',0]];
async function supabaseSession(env,fetcher,path,body,token){
  const key=String(env.SUPABASE_PUBLISHABLE_KEY||'');
  if(!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key))throw new HttpError(503,'Hesap bağlantısı hazır değil');
  const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),12000);
  try{
    const send=(...args)=>fetcher===globalThis.fetch?globalThis.fetch(...args):fetcher(...args);
    const response=await send('https://josgrvtrlgkmxtnajqbh.supabase.co/auth/v1/'+path,{
      method:'POST',redirect:'manual',signal:controller.signal,
      headers:{apikey:key,Accept:'application/json','Content-Type':'application/json','Cache-Control':'no-store',...(token?{Authorization:'Bearer '+token}:{})},
      ...(body?{body:JSON.stringify(body)}:{})
    });
    if(response.status===429)throw new HttpError(429,'Çok fazla giriş denemesi; daha sonra tekrar dene.');
    if([400,401,403,422].includes(response.status))throw new HttpError(401,'Giriş veya oturum geçersiz.');
    if(!response.ok)throw new HttpError(503,'Hesap hizmetine erişilemiyor.');
    if(path.startsWith('logout'))return null;
    const data=await response.json();
    if(!data||typeof data.access_token!=='string'||data.access_token.length>3500||!/^[-\w]+\.[-\w]+\.[-\w]+$/.test(data.access_token)||
       typeof data.refresh_token!=='string'||data.refresh_token.length>3500||!COOKIE_TOKEN.test(data.refresh_token)||
       !Number.isFinite(data.expires_in)||data.expires_in<=0)throw new HttpError(503,'Oturum yanıtı doğrulanamadı.');
    return data;
  }catch(error){if(error instanceof HttpError)throw error;throw new HttpError(503,'Hesap hizmetine erişilemiyor.');}
  finally{clearTimeout(timer);}
}
async function sessionAccount(request,env,fetcher,access){
  const checked=new Request(request.url,{headers:{Authorization:'Bearer '+access}});
  return await accountView(checked,env,fetcher);
}
async function accountSession(request,env,fetcher,headers){
  const url=new URL(request.url), action=url.pathname.slice(SESSION_PATH.length+1);
  const jobMatch=action.match(/^jobs(?:\/([0-9a-f]{64})(\/model|\/textured)?)?$/);
  if(jobMatch){
    const origin=request.headers.get('Origin'),site=request.headers.get('Sec-Fetch-Site');
    if((origin&&origin!==url.origin)||(site&&site!=='same-origin')||(request.method==='POST'&&origin!==url.origin))throw new HttpError(403,'Oturum isteğine izin yok');
    if(!((request.method==='POST'&&!jobMatch[1])||(request.method==='GET'&&jobMatch[1])))throw new HttpError(404,'Bulunamadı');
    const access=sessionCookies(request)[ACCESS_COOKIE];
    if(!access)throw new HttpError(401,'Forge hesabınla giriş yap');
    if(env.FORGE_ACCOUNT_JOBS!=='1')throw new HttpError(503,'Hesapla üretim henüz kapalı');
    // Never forward client Authorization or Cookie. Preserve only the input type
    // and size; the destination is fixed, not supplied by the browser.
    const target=new URL('/v1/kaggle-jobs'+(jobMatch[1]?'/'+jobMatch[1]+(jobMatch[2]||''):''),url.origin);
    if (request.method === 'POST' && url.searchParams.has('mode')) target.searchParams.set('mode',url.searchParams.get('mode'));
    const forwarded=new Request(target,request);
    forwarded.headers.delete('Cookie');
    forwarded.headers.set('Authorization','Bearer '+access);
    forwarded.headers.delete('x-forge-front-limits');
    return await worker.fetch(forwarded,env,{},fetcher);
  }
  if(request.method==='GET'&&action==='status'){
    const cookies=sessionCookies(request), access=cookies[ACCESS_COOKIE];
    if(!access)return sessionReply(200,{signed_in:false,can_refresh:!!cookies[REFRESH_COOKIE]},headers);
    try{return sessionReply(200,{signed_in:true,account:await sessionAccount(request,env,fetcher,access)},headers);}
    catch(error){if(error instanceof HttpError&&error.status===401)return sessionReply(200,{signed_in:false,can_refresh:!!cookies[REFRESH_COOKIE]},headers);throw error;}
  }
  if(request.method!=='POST'||!['login','refresh','logout'].includes(action))throw new HttpError(404,'Bulunamadı');
  // A same-origin POST is mandatory, even if another site is allowed to call
  // the old Bearer API. No GET mutation, no cross-site cookie session changes.
  if(request.headers.get('Origin')!==url.origin||!/^application\/json(?:;|$)/i.test(request.headers.get('Content-Type')||''))throw new HttpError(403,'Oturum isteğine izin yok');
  const cookies=sessionCookies(request);
  if(action==='logout'){
    let access=cookies[ACCESS_COOKIE];
    try{
      if(cookies[REFRESH_COOKIE]){
        const refreshed=await supabaseSession(env,fetcher,'token?grant_type=refresh_token',{refresh_token:cookies[REFRESH_COOKIE]});
        access=refreshed.access_token;
      }
      if(access)await supabaseSession(env,fetcher,'logout?scope=local',null,access);
      return sessionReply(200,{signed_in:false,revoked:true},headers,clearSession());
    }catch{return sessionReply(200,{signed_in:false,revoked:false},headers,clearSession());}
  }
  let body, path;
  if(action==='login'){
    // Limit the body before decoding; passwords never appear in responses or logs.
    const reader=request.body?.getReader();
    if(!reader)throw new HttpError(400,'Giriş bilgisi gerekli');
    const chunks=[];let bytes=0;
    while(true){const {done,value}=await reader.read();if(done)break;bytes+=value.length;if(bytes>4096){await reader.cancel();throw new HttpError(413,'Giriş bilgisi çok uzun');}chunks.push(value);}
    const all=new Uint8Array(bytes);let offset=0;for(const chunk of chunks){all.set(chunk,offset);offset+=chunk.length;}
    try{body=JSON.parse(new TextDecoder().decode(all));}catch{throw new HttpError(400,'Giriş bilgisi geçersiz');}
    if(typeof body?.email!=='string'||body.email.length>254||!body.email.includes('@')||typeof body.password!=='string'||!body.password||body.password.length>1024)throw new HttpError(400,'E-posta ve parola gerekli');
    body={email:body.email.trim(),password:body.password};
    path='token?grant_type=password';
  }else{
    if(!cookies[REFRESH_COOKIE])return sessionReply(200,{signed_in:false,can_refresh:false},headers,clearSession());
    body={refresh_token:cookies[REFRESH_COOKIE]};path='token?grant_type=refresh_token';
  }
  try{
    const tokens=await supabaseSession(env,fetcher,path,body);
    const account=await sessionAccount(request,env,fetcher,tokens.access_token);
    return sessionReply(200,{signed_in:true,account},headers,[[ACCESS_COOKIE,tokens.access_token,Math.max(1,Math.min(3600,Math.floor(tokens.expires_in)))],[REFRESH_COOKIE,tokens.refresh_token,604800]]);
  }catch(error){
    if(action==='refresh'&&error instanceof HttpError&&error.status===401)return sessionReply(200,{signed_in:false,can_refresh:false},headers,clearSession());
    throw error;
  }
}
function accountPage(){
  const nonce=crypto.randomUUID().replaceAll('-','');
  const page='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Forge Studio · Hesap</title><style nonce="'+nonce+'">'+
    'html{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#16191e;color:#eef0f2;font:15px system-ui;display:grid;place-items:center;min-height:100dvh;padding:16px}main{width:min(100%,420px);border:1px solid #505864;background:#222832;border-radius:12px;padding:20px}h1{font-size:21px;margin:0 0 8px}p{color:#bfc8d4;line-height:1.5}label{display:block;margin:12px 0 5px}input,button{width:100%;min-height:44px;padding:10px;border:1px solid #657080;border-radius:7px;background:#171b22;color:inherit;font:inherit}button{margin-top:12px;color:#f1d4a5;border-color:#8d7859}button:disabled{opacity:.5}a{color:#f1d4a5}#status{overflow-wrap:anywhere}small{color:#bfc8d4}[hidden]{display:none!important}'+
    '</style></head><body><main><h1>Forge Studio</h1><p>Hesabınla giriş yap. Sunucu anahtarı burada istenmez.</p><p id="status" role="status" aria-live="polite">Oturum kontrol ediliyor…</p><form id="login"><label for="email">E-posta</label><input id="email" type="email" autocomplete="username" required maxlength="254"><label for="password">Parola</label><input id="password" type="password" autocomplete="current-password" required maxlength="1024"><button id="submit" type="submit">Giriş yap</button></form><button id="logout" hidden>Çıkış yap</button><p><small>Üretim izni verilen hesaplar anahtarsız çalışabilir. Google girişi henüz açık değil.</small></p><a href="/">Editöre dön</a></main><script nonce="'+nonce+'">'+
    "const el=id=>document.getElementById(id);let busy=false;async function call(action,body){const post=body!==undefined;const r=await fetch('/v1/session/'+action,{method:post?'POST':'GET',credentials:'same-origin',cache:'no-store',redirect:'error',...(post?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});const d=await r.json();if(!r.ok)throw Error(d.error||'Bağlantı hatası');return d;}function render(d){el('login').hidden=d.signed_in;el('logout').hidden=!d.signed_in;el('status').textContent=d.signed_in?'Oturum açık. '+(d.account.generation_api_ready&&d.account.generation_enabled?'Üretim izni var.':'Hesapla üretim henüz kapalı.'):'Giriş yapabilirsin.';}async function run(fn){if(busy)return;busy=true;el('submit').disabled=true;el('logout').disabled=true;try{await fn();}catch(e){el('status').textContent=e.message||'İşlem başarısız.';}finally{busy=false;el('submit').disabled=false;el('logout').disabled=false;}}async function restore(){let d=await call('status');if(!d.signed_in&&d.can_refresh){const refresh=async()=>{const latest=await call('status');return latest.signed_in?latest:await call('refresh',{});};d=navigator.locks?await navigator.locks.request('forge-session-refresh',refresh):await refresh();}render(d);}el('login').addEventListener('submit',e=>{e.preventDefault();run(async()=>{const password=el('password').value;el('password').value='';render(await call('login',{email:el('email').value,password}));});});el('logout').onclick=()=>run(async()=>{const d=await call('logout',{});render(d);if(!d.revoked)el('status').textContent='Bu tarayıcıdan çıkıldı. Sunucu oturumu iptal edilemedi.';});run(restore);document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')run(restore);});"+
    '</script></body></html>';
  return new Response(page,{headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'nonce-"+nonce+"'; style-src 'nonce-"+nonce+"'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"}});
}

const worker = {
  async fetch(request, env, ctx, fetcher = fetch) {
    let headers = {};
    try {
      const url = new URL(request.url);
      if (url.protocol !== 'https:') throw new HttpError(403, 'Yalnız HTTPS bağlantısı kabul edilir');
      headers = cors(request, env);
      if (request.method === 'OPTIONS') return new Response(null, {status: 204, headers});
      if (request.method === 'GET' && (url.pathname === '/' || url.pathname === '/index.html')) return await editorPage(env);
      if (request.method === 'GET' && url.pathname === '/v1/account') {
        headers['X-Forge-Account-Revision']='account-production-v1';
        return json(200, await accountView(request, env, fetcher), headers);
      }
      if (request.method === 'GET' && url.pathname === '/hesap') return accountPage();
      if (url.pathname.startsWith(SESSION_PATH+'/')) return await accountSession(request,env,fetcher,headers);
      if (request.method === 'GET' && url.pathname === '/v1/account-version') return json(200,{revision:'account-production-v1'},headers);
      if (!KEY_FORMAT.test(String(env.FORGE_ACCESS_TOKEN || ''))) {
        throw new HttpError(503, 'Sunucu erişim anahtarı geçersiz biçimde (32-256 ASCII harf/rakam gerekli); yönetici yenilemeli');
      }
      const token = (request.headers.get('authorization') || '').replace(/^Bearer\s+/i, '');
      let account=null;
      if (!await sameSecret(token, env.FORGE_ACCESS_TOKEN)) {
        if (env.FORGE_ACCOUNT_JOBS !== '1') throw new HttpError(401,'Erişim anahtarı geçersiz');
        account=await accountView(request,env,fetcher);
        if (!account.generation_api_ready) throw new HttpError(503,'Güvenli hesap koordinatörü bağlı değil');
        if (!account.generation_enabled) throw new HttpError(403,'Bu hesapta üretim izni yok');
      }
      // Only an authenticated request can reach the singleton object.
      if (env.COORDINATED !== true && env.COORDINATOR) {
        const id=env.COORDINATOR.idFromName('forge-f01-singleton-v1');
        // The singleton may still run the previous deployment's environment for minutes (run 46334920356).
        // Carry this deployment's limits; the object applies the stricter. Any client copy is replaced.
        const forwarded=new Request(request);
        forwarded.headers.set(FRONT_LIMITS, JSON.stringify({max_new_per_day: Number(env.MAX_NEW_PER_DAY || 0),
          max_active: Number(env.MAX_ACTIVE || 1)}));
        return await env.COORDINATOR.get(id).fetch(forwarded);
      }
      if (env.REQUIRE_COORDINATOR === '1' && env.COORDINATED !== true) {
        throw new HttpError(503,'Güvenli iş koordinatörü bağlı değil');
      }
      const kaggle = new Kaggle(env, fetcher);
      if (request.method === 'GET' && url.pathname === '/v1/health') {
        if(account) throw new HttpError(403,'Yönetici erişimi gerekli');
        return json(200, await health(env, kaggle), headers);
      }
      const editor = url.pathname.startsWith('/v1/kaggle-jobs');
      if (request.method === 'POST' && (url.pathname === '/v1/jobs' || url.pathname === '/v1/kaggle-jobs')) {
        const {status, body} = await createJob(request, env, kaggle, account);
        return json(status, editor ? editorView(body) : body, headers);
      }
      const match = url.pathname.match(/^\/v1\/(?:kaggle-)?jobs\/([0-9a-f]{64})(\/model|\/textured)?$/);
      if (request.method === 'GET' && match) {
        let job = await env.JOBS.get(jobKey(match[1]), 'json');
        if (!job) throw new HttpError(404, 'İş bulunamadı');
        requireJobOwner(job,account);
        if (match[2]) {
          if (job.state !== 'ready') throw new HttpError(409, 'Model henüz hazır değil');
          const textured = match[2] === '/textured';
          if (textured && !job.summary.textured) throw new HttpError(404, 'Bu iş için dokulu model yok');
          const model = await env.JOBS.get(textured ? texturedKey(job.id) : modelKey(job.id), 'arrayBuffer');
          const expected = textured ? job.summary.textured.sha256 : job.summary.sha256;
          if (!model || await sha256(model) !== expected) throw new HttpError(500, 'Saklanan model doğrulanamadı');
          return new Response(model, {headers: {...headers, 'Content-Type': 'model/gltf-binary', 'Cache-Control': 'no-store',
            'Content-Length': String(model.byteLength)}});
        }
        job = await advance(env, kaggle, job);
        return json(200, editor ? editorView(job) : publicView(job), headers);
      }
      throw new HttpError(404, 'Bulunamadı');
    } catch (error) {
      const status = error instanceof HttpError ? error.status : 500;
      return json(status, {error: error instanceof HttpError ? error.message : 'Sunucu hatası',
        ...(error instanceof IntakeError ? {code: error.code} : {})}, headers);
    }
  },
};

export default worker;

// SQLite-backed Durable Object: one named instance across all edge regions.
// Only small job metadata goes to strongly consistent storage; existing editor/model
// bytes remain in the original KV namespace. No network I/O in a storage transaction.
const FRONT_LIMITS='x-forge-front-limits';

// Limits for the singleton: never looser than the front Worker's (newest) deployment. Without a valid
// header (the object reached some other way) its own environment applies.
function stricterLimits(env,header){
  let front;
  try { front=JSON.parse(header||''); } catch { return {}; }
  const pick=(own,theirs)=>Number.isFinite(theirs)&&theirs>=0?String(Math.min(Number(own||0),theirs)):own;
  return {MAX_NEW_PER_DAY:pick(env.MAX_NEW_PER_DAY,Number(front?.max_new_per_day)),
    MAX_ACTIVE:pick(env.MAX_ACTIVE||'1',Number(front?.max_active))};
}

export class ForgeCoordinator {
  constructor(state,env) {
    this.state=state;
    this.env=env;
    this.tail=Promise.resolve();
  }
  serial(fn) {
    const task = this.tail.then(fn);
    this.tail = task.catch(() => {});
    return task;
  }

  services(header) {
    const storage = this.state.storage, kv = this.env.JOBS;
    const metadata = key => key === 'active' || key.startsWith('day:') || key.startsWith('job:');
    const store = {
      get: async (key, type) => {
        if (!metadata(key)) return kv.get(key,type);
        const value = await storage.get(key);
        return value === undefined ? null : (type === 'json' ? JSON.parse(value) : value);
      },
      put: (key,value) => metadata(key) ? storage.put(key,value) : kv.put(key,value),
      delete: key => metadata(key) ? storage.delete(key) : kv.delete(key),
      batch: values => storage.put(values),
    };
    return {...this.env,...stricterLimits(this.env,header),JOBS:store,COORDINATED:true};
  }

  async schedule(env) {
    const active = await env.JOBS.get('active','json');
    if (active?.length && await this.state.storage.getAlarm() === null)
      await this.state.storage.setAlarm(Date.now()+90000);
  }

  fetch(request) {
    return this.serial(async () => {
      const header = request.headers.get(FRONT_LIMITS);
      const env = this.services(header);
      const response = await worker.fetch(request,env,this.state);
      // The authenticated front overwrites this header. Remember its restrictions after eviction.
      if (header && response.status !== 401 && response.status !== 403) {
        const storage = this.state.storage;
        if (await storage.get('scheduler:limits') !== header) await storage.put('scheduler:limits',header);
        await this.schedule(env);
      }
      return response;
    });
  }

  alarm() {
    return this.serial(async () => {
      const env = this.services(await this.state.storage.get('scheduler:limits'));
      const kaggle = new Kaggle(env,globalThis.fetch);
      try {
        for (const id of (await env.JOBS.get('active','json')) || []) {
          const job = await env.JOBS.get(jobKey(id),'json');
          if (job) await advance(env,kaggle,job);
        }
      } finally {
        await this.schedule(env);
      }
    });
  }
}
