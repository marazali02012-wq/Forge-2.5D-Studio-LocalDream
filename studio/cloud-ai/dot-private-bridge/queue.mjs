import { DurableObject } from "cloudflare:workers";
import { EDITOR } from "./editor.mjs";
import { LOGIN, modeFor, validSession, sessionRoute } from "./pilot_auth.mjs";

const MAX = 1500000;
const ACTIVE_CAP = 6;
const RETAINED_CAP = 48;
const LEASE = 6 * 60 * 1000;
const TTL = 24 * 60 * 60 * 1000;
const RECENT_WORKER = 15000, WORKER_WRITE_INTERVAL = 6000, CLAIM_DEADLINE = 45000, RESULT_DEADLINE = 280000, WORKER_BUDGET = 190;
const WORKER_SEEN = "bounded-worker-seen";
const headers = { "cache-control": "no-store", "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer" };
const json = (obj, status = 200) => Response.json(obj, { status, headers });
const err = (s, status) => json({ error: s }, status);
const binary = (body, mime) => new Response(body, { headers: { ...headers, "content-type": mime } });
const encoder = new TextEncoder();
const sha = async (b) => new Uint8Array(await crypto.subtle.digest("SHA-256", b));
const hex = (d) => [...d].map(x => x.toString(16).padStart(2, "0")).join("");
const jobPublic = (j) => ({ id: j.id, status: j.status, sha256: j.sha256 || null,
  bytes: j.bytes || 0, device: j.device || null, attempts: j.attempts,
  failure: j.failure || null,
  ...(j.claimBy ? { queue_ms: (j.started || j.finished || Date.now()) - j.created,
    production_ms: j.started ? (j.finished || Date.now()) - j.started : null } : {}) });
const isValidKey = (k) => typeof k === "string" && k.length >= 32 && k.length <= 128;
async function isToken(request, token) {
  if (!isValidKey(token)) return false;
  const str = request.headers.get("authorization") || "";
  if (str.length > 144 || !str.startsWith("Bearer ")) return false;
  const a = await sha(encoder.encode(str.slice(7))), b = await sha(encoder.encode(token));
  let different = 0;
  for (let i = 0; i < 32; ++i) different |= a[i] ^ b[i];
  return different === 0;
}
async function readBounded(request) {
  if (!request.body) return null;
  const declared = Number(request.headers.get("content-length"));
  if (declared > MAX) return null;
  const read = request.body.getReader();
  const parts = [];
  let n = 0;
  try {
    while (true) {
      const { value, done } = await read.read();
      if (done) break;
      n += value.byteLength;
      if (n > MAX) { await read.cancel(); return null; }
      parts.push(value);
    }
  } finally { read.releaseLock(); }
  if (!n) return null;
  const bytes = new Uint8Array(n);
  let pos = 0;
  for (const p of parts) { bytes.set(p, pos); pos += p.byteLength; }
  return bytes.buffer;
}
function imageType(b) {
  const d = new Uint8Array(b);
  if (d.length > 8 && [137,80,78,71,13,10,26,10].every((x,i) => x === d[i])) return "image/png";
  if (d.length > 4 && d[0] === 255 && d[1] === 216 && d[2] === 255) return "image/jpeg";
  if (d.length > 16 && String.fromCharCode(...d.slice(0,4)) === "RIFF" &&
      String.fromCharCode(...d.slice(8,12)) === "WEBP") return "image/webp";
  return null;
}
function glb(b) {
  if (b.byteLength < 28) return false;
  const d = new DataView(b);
  return d.getUint32(0,true) === 0x46546c67 && d.getUint32(4,true) === 2 && d.getUint32(8,true) === b.byteLength;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url), path = url.pathname;
    const mode = modeFor(url, env);
    if (!mode) return err("Özel test adresi henüz etkin değil.", 503);
    if (mode === "pilot" && (path === "/session" || path === "/session/end"))
      return sessionRoute(request, env, url, isToken);
    if (request.method === "GET" && path === "/") {
      const editor = env.FORGE_BOUNDED_WAIT === "1"
        ? EDITOR.replace("const fastDelivery = false;", "const fastDelivery = true;") : EDITOR;
      const html = mode === "local" ? editor : await validSession(request, env)
        ? editor.replace("const embeddedAuth = false;", "const embeddedAuth = true;") : LOGIN;
      return new Response(html, { headers: { ...headers,
        "content-type": "text/html; charset=utf-8",
        "content-security-policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" } });
    }
    if (!isValidKey(env.EDITOR_TOKEN) || !isValidKey(env.WORKER_TOKEN) || env.EDITOR_TOKEN === env.WORKER_TOKEN)
      return err("Test anahtarları yapılandırılmadı.", 503);
    if (path.startsWith("/api/")) {
      if (mode === "pilot" && request.method !== "GET" && request.headers.get("origin") !== url.origin)
        return err("İstek kaynağı geçersiz.", 403);
      if (!(mode === "pilot" ? await validSession(request, env) : await isToken(request, env.EDITOR_TOKEN)))
        return err("Yetki gerekli.", 401);
    } else if (path.startsWith("/worker/")) {
      if (!await isToken(request, env.WORKER_TOKEN)) return err("Yetki gerekli.", 401);
    } else return err("Bulunamadı.", 404);
    return env.QUEUE.getByName("private-owner-v1").fetch(request);
  }
};
export class ForgePrivateQueue extends DurableObject {
  now() { return Date.now(); }
  async sweep(store, now) {
    const jobs = [];
    for (const [key, j] of await store.list({ prefix: "job:", limit: RETAINED_CAP })) {
      if (j.created + TTL <= now) {
        await store.delete([key, "in:" + j.id, "out:" + j.id]);
        continue;
      }
      if (this.env.FORGE_BOUNDED_WAIT === "1" && !j.claimBy && (j.status === "queued" || j.status === "running")) {
        j.claimBy = j.created + CLAIM_DEADLINE;
        j.finishBy = j.created + RESULT_DEADLINE;
        if (j.status === "running") j.until = Math.min(j.until,j.finishBy);
        await store.put(key, j);
      }
      if (j.status === "queued" && j.claimBy && j.claimBy <= now) {
        j.status = "failed"; j.failure = "claim_timeout"; j.finished = now;
        await store.delete("in:" + j.id);
        await store.put(key, j);
      }
      if (j.status === "running" && j.until <= now) {
        j.status = j.claimBy || j.attempts >= 2 ? "failed" : "queued";
        delete j.lease;
        delete j.until;
        if (j.status === "failed") {
          j.failure = j.finishBy && now >= j.finishBy ? "result_timeout" : "worker_lost"; j.finished = now;
          await store.delete("in:" + j.id);
        }
        await store.put(key, j);
      }
      jobs.push(j);
    }
    return jobs.sort((a, b) => a.created - b.created);
  }
  async schedule(store, jobs) {
    const times = jobs.flatMap(j => j.status === "running" ? [j.until, j.created + TTL] : j.status === "queued" && j.claimBy ? [j.claimBy, j.created + TTL] : [j.created + TTL]);
    const next = times.length ? Math.min(...times) : null;
    const previous = await store.getAlarm();
    if (previous === next) return;
    if (next === null) await store.deleteAlarm();
    else await store.setAlarm(next);
  }
  async alarm() {
    const now = this.now();
    await this.ctx.storage.transaction(async store => {
      const jobs = await this.sweep(store, now);
      await this.schedule(store, jobs);
    });
  }
  async fetch(request) {
    const url = new URL(request.url), method = request.method, st = this.ctx.storage;
    const bounded = this.env.FORGE_BOUNDED_WAIT === "1";
    if (method === "POST" && url.pathname === "/api/jobs") {
      const bytes = await readBounded(request);
      if (!bytes) return err("Görsel boş veya 1,5 MB sınırını aşıyor.", 413);
      const mime = imageType(bytes);
      if (!mime) return err("PNG, JPEG veya WebP gerekli.", 415);
      const digest = hex(await sha(bytes)), id = crypto.randomUUID(), now = this.now();
      const res = await st.transaction(async store => {
        const jobs = await this.sweep(store, now);
        const duplicate = jobs.find(j => j.input_sha256 === digest && j.status !== "failed");
        if (!duplicate && bounded) {
          const seen = await store.get(WORKER_SEEN);
          const active = jobs.some(j => j.status === "queued" || j.status === "running");
          if (active || !Number.isFinite(seen) || now < seen || now - seen > RECENT_WORKER) {
            await this.schedule(store, jobs);
            return active ? "busy" : "offline";
          }
        }
        if (duplicate || jobs.length >= RETAINED_CAP || jobs.filter(j => j.status === "queued" || j.status === "running").length >= ACTIVE_CAP) {
          await this.schedule(store, jobs);
          return duplicate || null;
        }
        const j = { id, status: "queued", created: now, input_sha256: digest, mime, attempts: 0, ...(bounded ? { claimBy: now + CLAIM_DEADLINE, finishBy: now + RESULT_DEADLINE } : {}) };
        await store.put({ ["job:" + id]: j, ["in:" + id]: bytes });
        await this.schedule(store, [...jobs, j]);
        return j;
      });
      if (res === "busy") return err("Motor başka bir model üretiyor. Saatlerce süren sıraya eklenmedi; bitince yeniden dene.", 429);
      if (res === "offline") return err("Üretim motoru çevrimdışı. Fotoğraf kuyruğa alınmadı; motor bağlanınca tekrar dene.", 503);
      return res ? json(jobPublic(res), 202) : err("Pilot sınırı dolu: 6 açık iş veya 48 saklanan kayıt.", 429);
    }
    if (method === "POST" && url.pathname === "/worker/claim") {
      if (bounded && request.headers.get("x-forge-capability") !== "delivery-v2") return err("Uyumlu üretim motoru gerekli.", 426);
      const lease = crypto.randomUUID(), now = this.now();
      const result = await st.transaction(async store => {
        const jobs = await this.sweep(store, now);
        if (bounded) {
          const seen = await store.get(WORKER_SEEN);
          if (!Number.isFinite(seen) || now < seen || now - seen >= WORKER_WRITE_INTERVAL) await store.put(WORKER_SEEN, now);
        }
        const j = jobs.some(x => x.status === "running") ? null : jobs.find(x => x.status === "queued");
        if (!j) {
          await this.schedule(store, jobs);
          return null;
        }
        Object.assign(j, { status: "running", lease, until: Math.min(now + LEASE, j.finishBy ?? Infinity), started: now, attempts: j.attempts + 1 });
        await store.put("job:" + j.id, j);
        await this.schedule(store, jobs);
        return { id: j.id, lease, input_sha256: j.input_sha256, mime: j.mime, ...(j.claimBy ? { upright: true, compute_limit: WORKER_BUDGET } : {}) };
      });
      return result ? json(result) : new Response(null, { status: 204, headers });
    }
    const m = url.pathname.match(/^\/(api|worker)\/jobs\/([0-9a-f-]{36})(?:\/(input|result|fail|model))?$/);
    if (!m) return err("Bulunamadı.", 404);
    const [, role, id, action] = m, key = "job:" + id;
    if (role === "api" && method === "GET" && (!action || action === "model")) {
      const j = bounded ? await st.transaction(async store => {
        const jobs = await this.sweep(store, this.now());
        await this.schedule(store, jobs);
        return jobs.find(x => x.id === id);
      }) : await st.get(key);
      if (!j || j.created + TTL <= this.now()) return err("İş bulunamadı.", 404);
      if (!action) return json(jobPublic(j));
      if (j.status !== "done") return err("Model hazır değil.", 409);
      const model = await st.get("out:" + id);
      return model ? new Response(model, { headers: { ...headers, "content-type": "model/gltf-binary",
        "content-disposition": 'attachment; filename="forge.glb"', "x-sha256": j.sha256 } }) : err("Model bulunamadı.", 404);
    }
    if (role === "api" && method === "DELETE" && !action) {
      const now = this.now();
      const code = await st.transaction(async store => {
        const jobs = await this.sweep(store, now);
        const j = jobs.find(x => x.id === id);
        if (!j) { await this.schedule(store, jobs); return 404; }
        if (j.status !== "done" && j.status !== "failed") {
          await this.schedule(store, jobs);
          return 409;
        }
        await store.delete([key, "in:" + id, "out:" + id]);
        await this.schedule(store, jobs.filter(x => x.id !== id));
        return 204;
      });
      return code === 204 ? new Response(null, { status: 204, headers })
        : err(code === 404 ? "İş bulunamadı." : "Yalnız sonuçlanmış kayıt silinebilir.", code);
    }
    const lease = request.headers.get("x-forge-lease") || "";
    const active = (j) => j && j.status === "running" && j.lease === lease && j.until > this.now() && j.created + TTL > this.now();
    if (role === "worker" && method === "GET" && action === "input") {
      const j = await st.get(key);
      if (!active(j)) return err("Süreli iş izni geçersiz.", 409);
      const inBytes = await st.get("in:" + id);
      return inBytes ? binary(inBytes, j.mime) : err("Görsel bulunamadı.", 404);
    }
    if (role === "worker" && method === "POST" && (action === "fail" || action === "result")) {
      if (!active(await st.get(key))) return err("Süreli iş izni geçersiz.", 409);
      let bytes, digest, device;
      if (action === "result") {
        bytes = await readBounded(request);
        if (!bytes || !glb(bytes)) return err("Geçersiz veya sınırı aşan GLB.", 400);
        digest = hex(await sha(bytes));
        device = request.headers.get("x-forge-device");
        if (request.headers.get("x-sha256") !== digest || !(device === "cpu" || /^cuda:\d+$/.test(device || "")))
          return err("GLB özeti veya aygıt eşleşmedi.", 422);
      }
      const ok = await st.transaction(async store => {
        const j = await store.get(key);
        if (!active(j)) return false;
        const n = { ...j, status: action === "result" ? "done" : "failed", finished: this.now() };
        if (action === "fail") n.failure = "worker_reported";
        delete n.lease;
        delete n.until;
        if (bytes) { n.sha256 = digest; n.device = device; n.bytes = bytes.byteLength; await store.put("out:" + id, bytes); }
        await store.delete("in:" + id);
        await store.put(key, n);
        return true;
      });
      return ok ? json({ id, status: action === "result" ? "done" : "failed" }) : err("Süreli iş izni geçersiz.", 409);
    }
    return err("Bulunamadı.", 404);
  }
}

