// Forge F01 secure proxy for Cloudflare Workers (free plan). It never computes 3D:
// it authenticates the editor, stores the job state durably (KV), starts at most one
// private Kaggle CPU session per distinct image, and serves the mobile GLB that the
// session itself built and gated (triposg_kaggle_cpu_kernel.py -> mobile.glb).
//
// Bindings (wrangler.toml.example): KV namespace JOBS; secrets KAGGLE_API_TOKEN and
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
import {TEMPLATE, FILES_B64} from './kernel_bundle.mjs';

const KAGGLE = 'https://api.kaggle.com/v1/';
const KERNELS = 'kernels.KernelsApiService';
const DATASETS = 'datasets.DatasetApiService';
const BLOBS = 'blobs.BlobApiService';
const ENGINE_REVISION = '2c1c516d22d58db486a058d98d31bb6177344e06';
const MAX_IMAGE = 10 * 1024 * 1024;
const MAX_MODEL = 8_000_000;
const STATES = ['QUEUED', 'RUNNING', 'COMPLETE', 'ERROR', 'CANCEL_REQUESTED', 'CANCEL_ACKNOWLEDGED', 'NEW_SCRIPT'];
const MESSAGES = {
  dataset: 'Görsel özel Kaggle veri kümesine yüklendi, hazırlanıyor.',
  submitted: 'Kaggle CPU oturumu başlatıldı (yaklaşık 2-4 saat).',
  running: 'Kaggle CPU oturumu 3D modeli üretiyor (yaklaşık 2-4 saat).',
  verifying: 'Üretim bitti, mobil model doğrulanıyor.',
  ready: 'Mobil model hazır.',
  rejected: 'Üretim bitti ama mobil kalite kapısı geçmedi; model teslim edilmedi.',
  error: 'İş başarısız oldu.',
};

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

const hex = buffer => [...new Uint8Array(buffer)].map(b => b.toString(16).padStart(2, '0')).join('');
const sha256 = async data => hex(await crypto.subtle.digest('SHA-256', data));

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

function allowedHost(url, hosts, suffixes) {
  const u = new URL(url);
  return u.protocol === 'https:' && !u.username && !u.password && (u.port === '' || u.port === '443')
    && (hosts.includes(u.hostname) || suffixes.some(s => u.hostname.endsWith(s)));
}

export class Kaggle {
  constructor(env, fetcher = fetch) {
    if (!/^[\w-]+$/.test(env.KAGGLE_OWNER || '') || !/^KGAT_[!-~]+$/.test(env.KAGGLE_API_TOKEN || '')) {
      throw new HttpError(503, 'Kaggle sunucu ayarı eksik');
    }
    this.owner = env.KAGGLE_OWNER;
    this.token = env.KAGGLE_API_TOKEN;
    this.fetch = fetcher;
  }

  async rpc(service, method, body) {
    const response = await this.fetch(KAGGLE + service + '/' + method, {
      method: 'POST', redirect: 'manual',
      headers: {Authorization: 'Bearer ' + this.token, 'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    });
    const text = await response.text();
    let data;
    try { data = JSON.parse(text); } catch { throw new HttpError(502, 'Kaggle yanıtı okunamadı'); }
    if (!response.ok || !data || typeof data !== 'object' || data.error || data.errorMessage) {
      const error = new HttpError(502, 'Kaggle isteği reddetti');
      error.kaggleStatus = response.status;
      throw error;
    }
    return data;
  }

  // CPU only. Explicit paid scaling (anything but false) or an unreadable quota stops new jobs.
  async admitCpu() {
    let quotas;
    try { quotas = await this.rpc(KERNELS, 'GetAcceleratorQuotaStatistics', {}); } catch { return false; }
    if (!quotas || typeof quotas !== 'object') return false;
    return Object.values(quotas).every(q => !q || typeof q !== 'object' || !('isPayToScaleEnabled' in q)
      || q.isPayToScaleEnabled === false);
  }

  target(slug) { return {userName: this.owner, kernelSlug: slug}; }

  async status(slug) {
    const data = await this.rpc(KERNELS, 'GetKernelSessionStatus', this.target(slug));
    const raw = 'status' in data ? data.status : 0;     // proto3 omits QUEUED (0)
    const name = typeof raw === 'number' ? STATES[raw] : String(raw).toUpperCase();
    return {QUEUED: 'running', RUNNING: 'running', NEW_SCRIPT: 'running', COMPLETE: 'complete',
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

  async submit(slug, dataset, job) {
    const text = `FORGE_JOB_ID=${JSON.stringify(job)}\nFORGE_IMAGE_SHA256=${JSON.stringify(job)}\n`
      + `import base64 as _forge_b64, json as _forge_json\n`
      + `FORGE_FILES=_forge_json.loads(_forge_b64.b64decode(${JSON.stringify(FILES_B64)}).decode())\n`
      + `FORGE_BF16=False\n` + TEMPLATE;
    await this.rpc(KERNELS, 'SaveKernel', {
      slug: `${this.owner}/${slug}`, newTitle: slug, text, language: 'python', kernelType: 'script',
      isPrivate: true, enableGpu: false, enableTpu: false, enableInternet: true,
      sessionTimeoutSeconds: 9 * 3600, kernelExecutionType: 'SAVE_AND_RUN_ALL',
      datasetDataSources: [`${this.owner}/${dataset}`], kernelDataSources: [],
      competitionDataSources: [], modelDataSources: [],
    });
  }

  async mobileOutput(slug, job) {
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
    if (!report || report.job_id !== job || report.original_sha256 !== job || report.engine !== 'TripoSG'
        || report.actual_inference !== true || report.model_revision !== ENGINE_REVISION) {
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
    return {model, summary: {triangles: mobile.triangles, vertices: mobile.vertices, sha256: mobile.glb_sha256}};
  }
}

const jobKey = id => 'job:' + id;
const modelKey = id => 'model:' + id;
const slugs = id => ({slug: 'forge-f01-job-' + id.slice(0, 32), dataset: 'forge-f01-input-' + id.slice(0, 32)});

async function save(env, job) {
  job.updated = new Date().toISOString();
  await env.JOBS.put(jobKey(job.id), JSON.stringify(job));
  return job;
}

function publicView(job) {
  return {id: job.id, state: job.state, message: job.message || MESSAGES[job.state] || '',
    created: job.created, updated: job.updated, model: job.state === 'ready' ? job.summary : undefined};
}

async function createJob(request, env, kaggle) {
  const length = Number(request.headers.get('content-length') || 0);
  if (length > MAX_IMAGE) throw new HttpError(413, 'Görsel en fazla 10 MB olabilir');
  const bytes = await request.arrayBuffer();
  if (!bytes.byteLength || bytes.byteLength > MAX_IMAGE) throw new HttpError(413, 'Görsel boş veya çok büyük');
  const kind = imageType(bytes);
  if (!kind) throw new HttpError(415, 'Yalnız PNG, JPEG veya WebP');
  const id = await sha256(bytes);
  const existing = await env.JOBS.get(jobKey(id), 'json');
  // Same image: same job, never a new one. Only a job that failed before any
  // Kaggle session was requested (upload) may be started again.
  if (existing && !(existing.state === 'error' && !existing.submitted)) return {status: 200, body: publicView(existing)};
  const active = (await env.JOBS.get('active', 'json')) || [];
  if (active.length >= Number(env.MAX_ACTIVE || 3)) throw new HttpError(429, 'Aynı anda en fazla birkaç iş çalışabilir; biraz sonra deneyin');
  const day = 'day:' + new Date().toISOString().slice(0, 10);
  const today = Number(await env.JOBS.get(day) || 0);
  if (today >= Number(env.MAX_NEW_PER_DAY || 10)) throw new HttpError(429, 'Günlük yeni iş sınırına ulaşıldı');
  if (!await kaggle.admitCpu()) throw new HttpError(503, 'Kaggle hesabında ücretli ölçekleme kapalı olduğu doğrulanamadı; iş başlatılmadı');
  const {slug, dataset} = slugs(id);
  const job = await save(env, {id, state: 'reserved', created: new Date().toISOString(), slug, dataset, kind: kind[0]});
  await env.JOBS.put('active', JSON.stringify([...active, id]));
  await env.JOBS.put(day, String(today + 1));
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
  await env.JOBS.put('active', JSON.stringify(active.filter(id => id !== job.id)));
  return save(env, job);
}

// One idempotent step per status request; nothing long-running inside the Worker.
async function advance(env, kaggle, job) {
  if (job.state === 'reserved') {
    // Upload was interrupted: continue only if Kaggle already holds the dataset.
    if (await kaggle.datasetExists(job.dataset)) { job.state = 'dataset'; job.message = undefined; return save(env, job); }
    return finish(env, job, 'error', 'Görsel yüklemesi tamamlanmadı; görseli yeniden gönderin.');
  }
  if (job.state === 'dataset') {
    if (!await kaggle.datasetReady(job.dataset)) return job;
    if (!await kaggle.notebookExists(job.slug)) {
      if (!await kaggle.admitCpu()) {                    // re-checked right before compute starts
        job.message = 'Ücretli ölçeklemenin kapalı olduğu doğrulanamadı; oturum başlatılmadı, bekleniyor.';
        return save(env, job);
      }
      job.state = 'submitting';
      job.submitted = true;
      job.message = undefined;
      await save(env, job);
      await kaggle.submit(job.slug, job.dataset, job.id);
    }
    job.state = 'submitted';
    return save(env, job);
  }
  if (job.state === 'submitting') {
    // An earlier submit may or may not have reached Kaggle: never submit twice blindly.
    if (await kaggle.notebookExists(job.slug)) { job.state = 'submitted'; return save(env, job); }
    job.state = 'dataset';
    return save(env, job);
  }
  if (job.state === 'submitted' || job.state === 'running') {
    const status = await kaggle.status(job.slug);
    if (status === 'complete') { job.state = 'verifying'; return save(env, job); }
    if (status === 'error' || status === 'cancelled') return finish(env, job, 'error', 'Kaggle oturumu hata verdi veya iptal edildi.');
    if (status === 'running' && job.state !== 'running') { job.state = 'running'; return save(env, job); }
    return job;
  }
  if (job.state === 'verifying') {
    const result = await kaggle.mobileOutput(job.slug, job.id);
    if (result.rejected) {
      job.gates = result.gates;
      return finish(env, job, 'rejected', result.legacy ? 'Bu oturum mobil model üretmeyen eski şablonla çalıştı; model teslim edilmedi.' : MESSAGES.rejected);
    }
    await env.JOBS.put(modelKey(job.id), result.model);
    job.summary = result.summary;
    return finish(env, job, 'ready', MESSAGES.ready);
  }
  return job;
}

function cors(request, env) {
  const origin = request.headers.get('origin');
  const allowed = String(env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).filter(Boolean);
  if (origin && !allowed.includes(origin)) throw new HttpError(403, 'Bu kaynaktan erişime izin yok');
  return origin ? {'Access-Control-Allow-Origin': origin, Vary: 'Origin',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS'} : {};
}

const json = (status, body, headers) => new Response(JSON.stringify(body), {
  status, headers: {'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers}});

export default {
  async fetch(request, env, ctx, fetcher = fetch) {
    let headers = {};
    try {
      headers = cors(request, env);
      if (request.method === 'OPTIONS') return new Response(null, {status: 204, headers});
      const token = (request.headers.get('authorization') || '').replace(/^Bearer\s+/i, '');
      if (!await sameSecret(token, env.FORGE_ACCESS_TOKEN)) throw new HttpError(401, 'Erişim anahtarı geçersiz');
      const url = new URL(request.url);
      const kaggle = new Kaggle(env, fetcher);
      if (request.method === 'POST' && url.pathname === '/v1/jobs') {
        const {status, body} = await createJob(request, env, kaggle);
        return json(status, body, headers);
      }
      const match = url.pathname.match(/^\/v1\/jobs\/([0-9a-f]{64})(\/model)?$/);
      if (request.method === 'GET' && match) {
        let job = await env.JOBS.get(jobKey(match[1]), 'json');
        if (!job) throw new HttpError(404, 'İş bulunamadı');
        if (match[2]) {
          if (job.state !== 'ready') throw new HttpError(409, 'Model henüz hazır değil');
          const model = await env.JOBS.get(modelKey(job.id), 'arrayBuffer');
          if (!model || await sha256(model) !== job.summary.sha256) throw new HttpError(500, 'Saklanan model doğrulanamadı');
          return new Response(model, {headers: {...headers, 'Content-Type': 'model/gltf-binary', 'Cache-Control': 'no-store'}});
        }
        job = await advance(env, kaggle, job);
        return json(200, publicView(job), headers);
      }
      throw new HttpError(404, 'Bulunamadı');
    } catch (error) {
      const status = error instanceof HttpError ? error.status : 500;
      return json(status, {error: error instanceof HttpError ? error.message : 'Sunucu hatası'}, headers);
    }
  },
};
