export const EDITOR = `<!doctype html>
<html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forge Studio · Özel Bağlantı Testi</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#111925;color:#edf4ff}
body{margin:0 auto;max-width:38rem;padding:1rem}
main{background:#1c2b3e;border:1px solid #40556b;border-radius:1rem;padding:1.1rem}
h1{margin:0 0 .45rem;font-size:1.5rem}p{line-height:1.5}
label[hidden]{display:none}label{display:block;margin-top:1rem} input,button{box-sizing:border-box;width:100%;max-width:100%;margin-top:.35rem;padding:.72rem;border:1px solid #657c93;border-radius:.55rem}
button{font-weight:bold;color:#122627;background:#82dfc9;border:0}
button:disabled{opacity:.6} #status{min-height:3rem}
</style>
<main><h1>Forge Studio</h1><p>Özel Dot bağlantı testi. Görseli kuyruğa ekle, sonuç hazır olunca GLB’yi al.</p>
<label id="token-label">Özel test anahtarı<input id="token" type="password" autocomplete="off" maxlength="128"></label>
<label>Fotoğraf<input id="photo" type="file" accept="image/png,image/jpeg,image/webp"></label>
<button id="submit">Üret</button>
<button id="exit" hidden>Çıkış yap</button><p id="status" role="status" aria-live="polite">Fotoğraf bekleniyor.</p>
<button id="resume" hidden>Son işi takip et</button>
<button id="download" hidden>GLB indir</button>
<button id="discard" hidden>Kuyruktaki kaydı sil</button></main>
<script>
"use strict";
const el = (id) => document.getElementById(id);
const embeddedAuth = false;
const fastDelivery = false;
el("token-label").hidden = embeddedAuth;
el("exit").hidden = !embeddedAuth;
el("exit").onclick = async () => {
  const res = await fetch("/session/end", {method:"POST",cache:"no-store",redirect:"error"});
  if (res.status === 204) location.replace("/");
};
const status = (s) => { el("status").textContent = s; };
let token, job, readyBlob, busy = false;
const key = "forge-last-job-id";
function previous() {
  try { return sessionStorage.getItem(key); } catch { return null; }
}
function remember(id) {
  try { if (id) sessionStorage.setItem(key, id); else sessionStorage.removeItem(key); } catch {}
  el("resume").hidden = !id;
}
el("resume").hidden = !previous();
const stateText = { queued:"Sırada. Dot açıldığında işi alacak.", running:"Dot modeli üretiyor.",
  failed:"Üretim tamamlanamadı.", done:"GLB hazır." };
function within(end) {
  const remaining = end - Date.now();
  if (remaining <= 0) throw Error("5 dakika doldu. Yeni bir iş başlatılmadı. Son işi takip et düğmesiyle sonucu kontrol et.");
  return AbortSignal.timeout(remaining);
}
async function request(path, init = {}) {
  const res = await fetch(path, { ...init, cache:"no-store", redirect:"error",
    headers:{ ...init.headers, ...(embeddedAuth ? {} : {Authorization:"Bearer " + token}) } });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    const e = new Error(data.error || "Bağlantı kurulamadı.");
    e.status = res.status;
    throw e;
  }
  return res;
}
function setBusy(value) {
  busy = value;
  el("submit").disabled = value;
  el("resume").disabled = value;
}
async function follow(initial, end = Date.now() + (fastDelivery ? 300000 : 360000)) {
  job = initial;
  readyBlob = null;
  el("discard").hidden = true;
  remember(job.id);
  while (true) {
    const seconds = (ms) => Math.max(0, Math.round(ms / 1000)) + " sn";
    const detail = Number.isFinite(job.queue_ms) && job.status !== "failed"
      ? " Sıra: " + seconds(job.queue_ms) + (Number.isFinite(job.production_ms) ? " · Motor ve sonuç aktarımı: " + seconds(job.production_ms) : "") : "";
    status(job.failure === "claim_timeout" ? "Motor 45 saniyede işi almadı. Üretim başlamadı ve görsel kuyruktan kaldırıldı."
      : job.failure === "result_timeout" ? "GLB zamanında hazırlanamadı. 5 dakikalık hedefi korumak için iş sonlandırıldı."
      : job.failure === "worker_lost" ? "Motor yanıt vermedi; iş sonlandırıldı. Yeniden deneyebilirsin."
      : (stateText[job.status] || "Bekliyor.") + detail);
    if (job.status === "done") {
      if (fastDelivery) {
        status("GLB geldi, dosya doğrulanıyor…");
        readyBlob = await acquireModel(end);
        status("GLB hazır." + detail);
      }
      el("download").hidden = false; el("discard").hidden = false; return;
    }
    if (job.status === "failed") { el("discard").hidden = false; return; }
    if (Date.now() >= end) {
      status("İş hâlâ bekliyor. Son işi takip et düğmesiyle tekrar bakabilirsin.");
      return;
    }
    await new Promise(r => setTimeout(r, Math.min(job.status === "queued" ? 8000 : 3000, Math.max(0,end-Date.now()))));
    job = await (await request("/api/jobs/" + job.id, fastDelivery ? {signal:within(end)} : {})).json();
  }
}
el("submit").onclick = async () => {
  if (busy) return;
  const img = el("photo").files[0];
  token = el("token").value.trim();
  if ((!embeddedAuth && !token) || !img) { status("Anahtarı ve fotoğrafı seç."); return; }
  if (img.size > 1500000) { status("Fotoğraf 1,5 MB sınırını aşıyor."); return; }
  setBusy(true);
  el("download").hidden = true;
  try {
    const end=Date.now() + (fastDelivery ? 300000 : 360000);
    await follow(await (await request("/api/jobs",{ method:"POST", body:img,
      headers:{"content-type":img.type}, ...(fastDelivery ? {signal:within(end)} : {}) })).json(),end);
  } catch (e) { status(e.name === "TimeoutError" ? "5 dakika doldu. Yeni bir iş başlatılmadı. Son işi takip et düğmesiyle sonucu kontrol et." : e.message); }
  finally { setBusy(false); }
};
el("resume").onclick = async () => {
  if (busy) return;
  const id = previous();
  token = el("token").value.trim();
  if (!id || (!embeddedAuth && !token)) { status("Son işi görmek için test anahtarını gir."); return; }
  setBusy(true);
  el("download").hidden = true;
  try { await follow(await (await request("/api/jobs/" + id)).json()); }
  catch (e) { if (e.status === 404) remember(null); status(e.message); }
  finally { setBusy(false); }
};
el("discard").onclick = async () => {
  if (busy || !job || !confirm("Bu sonuç kuyruktan silinsin mi? İndirdiğin dosya silinmez.")) return;
  setBusy(true);
  try {
    await request("/api/jobs/" + job.id, { method:"DELETE" });
    remember(null);
    job = null;
    el("download").hidden = true;
    el("discard").hidden = true;
    status("Kayıt silindi.");
  } catch (e) { status(e.message); }
  finally { setBusy(false); }
};
async function acquireModel(end) {
  const r=await request("/api/jobs/"+job.id+"/model",fastDelivery ? {signal:within(end)} : {});
  const bytes=await r.arrayBuffer();
  if (bytes.byteLength !== job.bytes || bytes.byteLength < 28 || bytes.byteLength > 1500000) throw Error("GLB boyutu doğrulanamadı.");
  const sum=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(x=>x.toString(16).padStart(2,"0")).join("");
  if (sum !== job.sha256) throw Error("İndirilen GLB doğrulanamadı.");
  if (fastDelivery) within(end);
  return new Blob([bytes],{type:"model/gltf-binary"});
}
el("download").onclick = async () => {
  try {
    const blob = fastDelivery ? readyBlob : await acquireModel(Infinity);
    if (!blob) throw Error("GLB henüz doğrulanmadı.");
    const u = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = u; a.download = "forge.glb"; a.click();
    setTimeout(()=>URL.revokeObjectURL(u),60000); status("GLB indirildi. Aygıt: "+job.device+".");
  } catch (e) { status(e.message); }
};
</script></html>`;

