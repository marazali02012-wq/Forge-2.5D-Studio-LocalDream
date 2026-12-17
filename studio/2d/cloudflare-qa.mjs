import { createHash } from 'node:crypto';
import { existsSync, lstatSync, realpathSync, writeFileSync } from 'node:fs';
import { isAbsolute, join } from 'node:path';

const MODEL = 'flux-2-klein-4b';
const IMAGE_LIMIT = 12 * 1024 * 1024;
const BODY_LIMIT = Math.ceil(IMAGE_LIMIT * 4 / 3) + 4096;
const fail = (status, message) => Object.assign(new Error(message), {status});

async function readJson(response) {
  const len = response.headers.get('content-length');
  if (!/^application\/json(?:;|$)/i.test(response.headers.get('content-type') || '') ||
      (len !== null && (!/^\d+$/.test(len) || Number(len) > BODY_LIMIT)) ||
      !response.body) {
    void response.body?.cancel().catch(() => {});
    throw fail(502, 'Geçersiz motor yanıtı.');
  }
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    for (;;) {
      const {value,done} = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > BODY_LIMIT) {
        void reader.cancel().catch(() => {});
        throw fail(502, 'Geçersiz motor yanıtı.');
      }
      chunks.push(Buffer.from(value));
    }
    return JSON.parse(Buffer.concat(chunks, total).toString('utf8'));
  } finally {
    reader.releaseLock();
  }
}

// One reservation per UTC day and account on this ledger, even across process
// restarts. Operator must use the same private, persistent directory: this
// cannot enforce quotas across machines, other clients, or different ledgers.
export function cloudflareQAProvider(env, {
  fetchImpl = globalThis.fetch, now = Date.now, localOnly = false, inspectImage,
} = {}) {
  const account = env.CLOUDFLARE_ACCOUNT_ID;
  const token = env.CLOUDFLARE_API_TOKEN;
  const dir = env.FORGE_CF_QA_LEDGER_DIR;
  const attestedDate = env.FORGE_CF_FREE_VERIFIED_DATE;
  const neurons = env.FORGE_CF_FREE_NEURONS_LEFT;
  let stopped = false;
  function check() {
    if (localOnly !== true || env.FORGE_CF_QA_ENABLE !== '1')
      return {reason:'Yalnız yerel ve elle etkinleştirilen test.'};
    if (typeof inspectImage !== 'function' || typeof fetchImpl !== 'function' ||
        !/^[a-f0-9]{32}$/i.test(account || '') || typeof token !== 'string' ||
        !/^[A-Za-z0-9_-]{16,256}$/.test(token)) {
      return {reason:'Sınırlı sunucu yetkisi veya test ayarları eksik.'};
    }
    if (stopped) return {reason:'Bu süreçte test durdu. Otomatik tekrar yok.'};
    try {
      const date = new Date(now()).toISOString().slice(0,10);
      if (env.FORGE_CF_WORKERS_PLAN !== 'free' || attestedDate !== date ||
          !/^\d{1,5}$/.test(neurons || '') || Number(neurons) < 60 || Number(neurons) > 10000)
        return {reason:'Güncel ücretsiz plan ve en az 60 kullanılabilir neuron operatör tarafından doğrulanmalı.'};
      if (!isAbsolute(dir || '') || realpathSync(dir) !== dir) throw new Error();
      const info = lstatSync(dir);
      if (!info.isDirectory() || (info.mode & 0o777) !== 0o700 ||
          (typeof process.getuid === 'function' && info.uid !== process.getuid())) throw new Error();
      const accountTag = createHash('sha256').update(account.toLowerCase()).digest('hex');
      const ledger = join(dir, `cf-klein-${accountTag}-${date}.used`);
      return existsSync(ledger) ? {reason:'Bugünkü tek yerel test hakkı kullanıldı.'} : {ledger};
    } catch {
      return {reason:'Özel ve kalıcı test sayaç dizini yapılandırılmalı.'};
    }
  }

  return {
    id:'cf-klein-qa', label:'Cloudflare Klein 4B (yerel deneme)',
    portraitOnly:true, exactSize:[512,768], manualOnly:true, verifiedFree:false,
    models:[{id:MODEL,label:'FLUX.2 Klein 4B',verifiedFree:false}],
    reference:false, seed:false, minSide:512, step:8, maxSide:768, maxPixels:512*768, waitSeconds:0,
    get available(){return Boolean(check().ledger);},
    get reason(){return check().reason || '';},
    async generate({model,prompt,width,height,seed,reference,signal}) {
      if (model !== MODEL || width !== 512 || height !== 768 || seed != null || reference != null ||
          typeof prompt !== 'string' || !prompt.trim() || Buffer.byteLength(prompt,'utf8') > 1600 ||
          /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/.test(prompt))
        throw fail(400,'Bu test yalnızca 512×768 portre üretir.');
      if (signal?.aborted) throw fail(504,'Üretim iptal edildi.');
      const gate = check();
      if (!gate.ledger) throw fail(503,gate.reason);
      try {
        writeFileSync(gate.ledger,'reserved\n',{mode:0o600,flag:'wx'});
      } catch {
        throw fail(503,'Bu test için güvenli kota rezervasyonu yapılamadı.');
      }
      stopped = true;
      const body = new FormData();
      body.set('prompt',prompt.trim().replace(/[\t\n\r]+/g,' '));
      body.set('width','512');
      body.set('height','768');
      let response;
      try {
        response = await fetchImpl(`https://api.cloudflare.com/client/v4/accounts/${account}/ai/run/@cf/black-forest-labs/${MODEL}`,{
          method:'POST',headers:{Authorization:`Bearer ${token}`},body,redirect:'error',signal
        });
      } catch {
        throw fail(signal?.aborted ? 504 : 502,'Motor isteği tamamlanamadı.');
      }
      if (!response.ok) {
        void response.body?.cancel().catch(() => {});
        throw fail([401,402,403,429,503,504].includes(response.status) ? response.status : 502,'Motor isteği reddedildi.');
      }
      try {
        const parsed = await readJson(response);
        const b64 = parsed?.result?.image;
        if (parsed?.success !== true || typeof b64 !== 'string' || !b64 || b64.length % 4 ||
            b64.length > Math.ceil(IMAGE_LIMIT * 4 / 3) ||
            !/^[A-Za-z0-9+/]+={0,2}$/.test(b64)) throw new Error();
        const bytes=Buffer.from(b64,'base64');
        if (!bytes.byteLength || bytes.byteLength > IMAGE_LIMIT || bytes.toString('base64') !== b64) throw new Error();
        const meta=inspectImage(bytes);
        if (meta?.width !== 512 || meta?.height !== 768 || !['image/png','image/jpeg','image/webp'].includes(meta.mime)) throw new Error();
        return {bytes,mime:meta.mime};
      } catch {
        throw fail(signal?.aborted ? 504 : 502,'Motor doğrulanabilir bir portre döndürmedi.');
      }
    },
  };
}
