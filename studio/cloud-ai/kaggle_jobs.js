const kaggleDialog = $('forgeKaggleDialog');
const kaggleStatus = $('forgeKaggleStatus');
const kaggleStart = $('forgeKaggleStart');
const kaggleOpenModel = $('forgeKaggleOpenModel');
let pendingKaggleModel = null;
let forgeProductionClock = null;
function updateForgeProductionMode() {
  $('forgeProductionModeHint').textContent = $('forgeKaggleMode').value === 'animated'
    ? 'Karakteri kemik ve hareketleriyle üretir.'
    : 'Eşya veya nesneyi animasyonsuz GLB olarak üretir.';
}
function startForgeProductionClock() {
  const elapsed = $('forgeProductionElapsed');
  const started = performance.now();
  const render = () => {
    const seconds = Math.max(0, Math.floor((performance.now() - started) / 1000));
    elapsed.textContent = 'Bu denemede geçen: ' + Math.floor(seconds / 60) + ' dk ' + seconds % 60 + ' sn';
  };
  clearInterval(forgeProductionClock);
  elapsed.hidden = false;
  render();
  forgeProductionClock = setInterval(render, 1000);
  return () => {clearInterval(forgeProductionClock); forgeProductionClock = null; render();};
}
function forgeProductionMessage(job) {
  const message = typeof job.message === 'string' ? job.message : 'Üretim durumu bekleniyor.';
  // Older servers attach the same generic estimate to both stages. It is not a job ETA.
  return ['submitted','running'].includes(job.status)
    ? message.replace(/\s*\(yaklaşık 2[-–]4 saat\)\.?$/i, '.')
    : message;
}
let forgeAccountState=null;
const forgeAccountHost=()=>location.protocol==='https:'&&location.hostname==='forge-f01-proxy.forge-8ebdafe353b8.workers.dev';
async function restoreForgeAccount(){
  if(!forgeAccountHost())return null;
  const call=async(action,post=false)=>{
    const r=await fetch('/v1/session/'+action,{method:post?'POST':'GET',credentials:'same-origin',redirect:'error',cache:'no-store',...(post?{headers:{'Content-Type':'application/json'},body:'{}'}:{})});
    if(!r.ok)throw Error('Hesap bağlantısı kullanılamıyor');
    return await r.json();
  };
  let s=await call('status');
  if(!s.signed_in&&s.can_refresh){
    const refresh=async()=>{const latest=await call('status');return latest.signed_in?latest:await call('refresh',true)};
    s=navigator.locks?await navigator.locks.request('forge-session-refresh',refresh):await refresh();
  }
  forgeAccountState=s;
  return s;
}
function accountMode(s){return !!(s?.signed_in&&s.account?.generation_enabled&&s.account?.generation_api_ready)}
async function updateForgeAccount(){
  if(!forgeAccountHost())return;
  $('forgeAccountInfo').hidden=false;
  let s;
  try{s=await restoreForgeAccount()}catch{forgeAccountState=null}
  const ready=accountMode(s);
  $('forgeManualAccess').hidden=ready;
  for(const id of ['forgeKaggleAccess','forgeKaggleServer']){
    const input=$(id);input.hidden=ready;
    const label=kaggleDialog.querySelector('label[for="'+id+'"]');if(label){label.hidden=ready;label.style.display=ready?'none':'block';}
    if(ready&&id==='forgeKaggleAccess')input.value='';
    if(ready&&id==='forgeKaggleServer')input.value=location.origin+'/';
  }
  $('forgeAccountStatus').textContent=ready?'Oturum açık · Anahtarsız üretim':s?.signed_in?'Hesapta üretim izni yok.':'Hesapla giriş yap veya yönetici anahtarını kullan.';
}
window.addEventListener('focus',()=>{if(kaggleDialog.open)updateForgeAccount()});


function openKaggleModel() {
  if (!pendingKaggleModel) return;
  kaggleDialog.close();
  if (pendingKaggleModel instanceof Blob) {
    openAnimated(pendingKaggleModel);
    pendingKaggleModel = null;
    kaggleOpenModel.hidden = true;
  } else if (showForgeAI(pendingKaggleModel)) {
    pendingKaggleModel = null;
    kaggleOpenModel.hidden = true;
  }
}

$('forgeKaggleOpen').onclick = () => {
  aiTools.close();
  // Served by the Forge Worker itself (https): the API is on the same origin.
  const server = $('forgeKaggleServer');
  if (!server.value && location.protocol === 'https:') server.value = location.origin + '/';
  if (!forgeAccountHost() && !server.dataset.modeChosen) $('forgeKaggleMode').value = 'static';
  $('forgeKaggleMode').onchange = () => { server.dataset.modeChosen = '1'; updateForgeProductionMode(); };
  updateForgeProductionMode();
  kaggleDialog.showModal();
  updateForgeAccount();
};
$('forgeKaggleClose').onclick = () => kaggleDialog.close();
kaggleOpenModel.onclick = openKaggleModel;

kaggleStart.onclick = async () => {
  // A tap-selected cut-out of this same file (tap_select.js) goes instead of the photo.
  const picked = $('forgeKaggleImage').files[0];
  const image = forgeTapCutout && forgeTapCutout.file === picked ? forgeTapCutout.blob : picked;
  if (!image || !['image/png', 'image/jpeg', 'image/webp'].includes(image.type)
      || !image.size || image.size > 5 * 1024 * 1024) {
    kaggleStatus.textContent = 'En fazla 5 MiB boyutunda bir PNG, JPEG veya WebP seç.';
    return;
  }
  let url;
  try {
    url = new URL($('forgeKaggleServer').value.trim());
    if (url.username || url.password || url.search || url.hash || url.pathname !== '/' ||
        !(url.protocol === 'https:' ||
          (url.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(url.hostname)))) {
      throw Error();
    }
  } catch {
    kaggleStatus.textContent = 'Forge sunucusunun HTTPS kök adresini gir.';
    return;
  }
  const tokenInput = $('forgeKaggleAccess');
  const token = tokenInput.value;
  let useAccount=false;
  if(!token&&forgeAccountHost()&&url.origin===location.origin){
    try{useAccount=accountMode(await restoreForgeAccount())}catch{}
  }
  if (!token&&!useAccount) {
    kaggleStatus.textContent = forgeAccountHost()?'Üretim izni olan Forge hesabınla giriş yap veya yönetici anahtarını gir.':'Forge erişim anahtarını gir.';
    return;
  }
  if (!confirm('Görseli Forge sunucusuna gönderip 3D üretim başlat?')) return;
  tokenInput.value = '';
  pendingKaggleModel = null;
  kaggleOpenModel.hidden = true;
  $('forgeKaggleTextured').hidden = true;
  kaggleStart.disabled = true;
  kaggleStatus.textContent = 'İş kaydediliyor…';
  const stopProductionClock = startForgeProductionClock();

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 75000);
    try {
      const target=useAccount?location.origin+path.replace(/^\/v1\/kaggle-jobs/,'/v1/session/jobs'):url.origin+path;
      const send=()=>fetch(target, {
        ...options, headers: {...options.headers,...(useAccount?{}:{Authorization:'Bearer '+token})},
        signal: controller.signal, redirect: 'error', cache: 'no-store', credentials:useAccount?'same-origin':'omit',
      });
      let response=await send();
      if(useAccount&&response.status===401){
        if(accountMode(await restoreForgeAccount()))response=await send();
      }
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw Error(typeof detail.error === 'string' ? detail.error : 'Forge HTTP ' + response.status);
      }
      if (!path.endsWith('/model') && !path.endsWith('/textured')) return await response.json();
      const length = Number(response.headers.get('Content-Length'));
      if (response.headers.get('Content-Type') !== 'model/gltf-binary'
          || !Number.isInteger(length) || length < 28 || length > 8e6) {
        throw Error('Sunucu geçerli boyutta GLB göndermedi.');
      }
      const buffer = await response.arrayBuffer();
      if (buffer.byteLength !== length) throw Error('GLB eksik indirildi.');
      return buffer;
    } finally {
      clearTimeout(timer);
    }
  }

  try {
    const jobsPath = '/v1/kaggle-jobs';
    const animated = $('forgeKaggleMode').value === 'animated';
    let job = await request(jobsPath + (animated ? '?mode=animated' : ''), {
      method: 'POST', headers: {'Content-Type': image.type}, body: image,
    });
    if (!/^[0-9a-f]{64}$/.test(job.id)) throw Error('İş kimliği geçersiz.');
    const jobPath = jobsPath + '/' + job.id;
    const started = Date.now();
    // The server reports "timed_out" by its provider's own limit (3 h, Kaggle CPU 10 h).
    const deadline = started + 10 * 3600_000;
    // The Worker starts the notebook on a status GET once the uploaded dataset is ready.
    // Probe once after 3 s, then resume the old cadence. If indexing is still pending,
    // preserve the original second checkpoint at 15 s instead of waiting another 15 s.
    let earlyDatasetPoll = job.status === 'dataset';
    let nextDelay = earlyDatasetPoll ? 3000 : 15000;
    while (true) {
      kaggleStatus.textContent = forgeProductionMessage(job);
      if (job.status === 'ready') {
        if (animated && job.mode !== 'animated') throw Error('Bu sunucu animasyonlu karakter teslim etmedi.');
        const bytes = await request(jobPath + '/model');
        pendingKaggleModel = animated ? new Blob([bytes], {type:'model/gltf-binary'}) : parseForgeAiGLB(bytes);
        kaggleOpenModel.hidden = false;
        kaggleStatus.textContent = 'GLB hazır. Editörde açabilirsin.';
        if (job.textured) {
          // Item 11: UV + baked texture (GLB with baseColorTexture) as a separate download; the
          // editor itself keeps the vertex-coloured model.
          const textured = $('forgeKaggleTextured');
          textured.hidden = false;
          textured.onclick = async () => {
            try {
              const data = await request(jobPath + '/textured');
              const link = document.createElement('a');
              link.href = URL.createObjectURL(new Blob([data], {type: 'model/gltf-binary'}));
              link.download = 'forge-' + job.id.slice(0, 12) + '-dokulu.glb';
              link.click();
              setTimeout(() => URL.revokeObjectURL(link.href), 60000);
            } catch (error) {
              kaggleStatus.textContent = 'Dokulu GLB indirilemedi: ' + error.message;
            }
          };
        }
        if (kaggleDialog.open) openKaggleModel();
        break;
      }
      if (['error', 'cancelled', 'timed_out'].includes(job.status)) break;
      if (Date.now() >= deadline) {
        kaggleStatus.textContent = 'Bekleme süresi doldu. Aynı görsel ile mevcut işi tekrar kontrol et.';
        break;
      }
      await new Promise(resolve => setTimeout(resolve, nextDelay));
      const wasEarlyDatasetPoll = earlyDatasetPoll;
      earlyDatasetPoll = false;
      nextDelay = 15000;
      // Mobile networks and server restarts drop single polls. The job is
      // server-side and idempotent, so retry transient failures a few times.
      for (let attempt = 1; ; attempt++) {
        try {
          job = await request(jobPath);
          if (wasEarlyDatasetPoll && attempt === 1 && job.status === 'dataset') {
            nextDelay = Math.max(3000, started + 15000 - Date.now());
          }
          break;
        } catch (error) {
          const transient = error.name === 'AbortError' || error instanceof TypeError
            || /^Forge HTTP 5\d\d$/.test(error.message);
          if (!transient || attempt >= 6) throw error;
          kaggleStatus.textContent = 'Bağlantı koptu, yeniden deneniyor (' + attempt + '/5)…';
          await new Promise(resolve => setTimeout(resolve, 15000));
        }
      }
    }
  } catch (error) {
    kaggleStatus.textContent = error.name === 'AbortError'
      ? 'Bağlantı zaman aşımına uğradı. Aynı görsel ile mevcut işi tekrar kontrol et.'
      : error.message;
  } finally {
    stopProductionClock();
    kaggleStart.disabled = false;
  }
};
