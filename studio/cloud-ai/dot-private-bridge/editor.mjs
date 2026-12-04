export const EDITOR = `<!doctype html>
<html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forge Studio · Özel Bağlantı Testi</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#111925;color:#edf4ff}
body{margin:0 auto;max-width:38rem;padding:1rem}
main{background:#1c2b3e;border:1px solid #40556b;border-radius:1rem;padding:1.1rem}
h1{margin:0 0 .45rem;font-size:1.5rem}p{line-height:1.5}
label{display:block;margin-top:1rem} input,button{box-sizing:border-box;width:100%;max-width:100%;margin-top:.35rem;padding:.72rem;border:1px solid #657c93;border-radius:.55rem}
button{font-weight:bold;color:#122627;background:#82dfc9;border:0}
button:disabled{opacity:.6} #status{min-height:3rem}
</style>
<main><h1>Forge Studio</h1><p>Özel Dot bağlantı testi. Görseli kuyruğa ekle, sonuç hazır olunca GLB’yi al.</p>
<label>Özel test anahtarı<input id="token" type="password" autocomplete="off" maxlength="128"></label>
<label>Fotoğraf<input id="photo" type="file" accept="image/png,image/jpeg,image/webp"></label>
<button id="submit">Üret</button><p id="status" role="status" aria-live="polite">Fotoğraf bekleniyor.</p>
<button id="download" hidden>GLB indir</button></main>
<script>
"use strict";
const el = (id) => document.getElementById(id);
const status = (s) => { el("status").textContent = s; };
let token, job, busy = false;
const stateText = { queued:"Sırada. Dot açıldığında işi alacak.", running:"Dot modeli üretiyor.",
  failed:"Üretim tamamlanamadı.", done:"GLB hazır." };
async function request(path, init = {}) {
  const res = await fetch(path, { ...init, cache:"no-store", redirect:"error",
    headers:{ ...init.headers, Authorization:"Bearer " + token } });
  if (!res.ok) throw new Error((await res.json()).error || "Bağlantı kurulamadı.");
  return res;
}
el("submit").onclick = async () => {
  if (busy) return;
  const img = el("photo").files[0];
  token = el("token").value.trim();
  if (!token || !img) { status("Anahtarı ve fotoğrafı seç."); return; }
  if (img.size > 1500000) { status("Fotoğraf 1,5 MB sınırını aşıyor."); return; }
  busy = true;
  el("submit").disabled = true;
  el("download").hidden = true;
  try {
    job = await (await request("/api/jobs",{ method:"POST", body:img, headers:{"content-type":img.type} })).json();
    for (let n = 0; n < 240; n++) {
      status(stateText[job.status] || "Bekliyor.");
      if (job.status === "done" || job.status === "failed") break;
      await new Promise(r => setTimeout(r, 2500));
      job = await (await request("/api/jobs/" + job.id)).json();
    }
    if (job.status === "done") el("download").hidden = false;
    else if (job.status !== "failed") status("İş kuyrukta. Aynı fotoğrafla tekrar bakabilirsin.");
  } catch (e) { status(e.message); }
  finally { busy = false; el("submit").disabled = false; }
};
el("download").onclick = async () => {
  try {
    const bytes = await (await request("/api/jobs/"+job.id+"/model")).arrayBuffer();
    const sum = [...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(x=>x.toString(16).padStart(2,"0")).join("");
    if (sum !== job.sha256) throw Error("İndirilen GLB doğrulanamadı.");
    const u = URL.createObjectURL(new Blob([bytes],{type:"model/gltf-binary"}));
    const a = document.createElement("a"); a.href = u; a.download = "forge.glb"; a.click();
    setTimeout(()=>URL.revokeObjectURL(u),2000); status("GLB indirildi. Aygıt: "+job.device+".");
  } catch (e) { status(e.message); }
};
</script></html>`;
