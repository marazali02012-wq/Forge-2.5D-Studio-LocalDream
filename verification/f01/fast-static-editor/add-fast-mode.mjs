import fs from 'node:fs';
import assert from 'node:assert/strict';

const [original,target]=process.argv.slice(2);
assert(original&&target&&original!==target,'Usage: add-fast-mode.mjs original.html new.html');
const html=fs.readFileSync(original,'utf8');
assert(html.includes('id="cleanLive"')&&!html.includes('id="fastStaticDialog"'));
const tail='</body>';
assert(html.includes(tail));
const ui=`
<dialog id="fastStaticDialog" aria-labelledby="fastTitle" style="width:min(420px,92vw);max-height:90dvh;box-sizing:border-box;overflow:auto;background:#202a36;color:white;padding:12px">
<h2 id="fastTitle" style="margin:0">Hızlı statik · Yerel CPU</h2>
<p>Hazır TripoSR ile animasyonsuz GLB. Detaylı sunucu modu değişmez.</p>
<label style="display:block" for="fastStaticFile">Görsel: PNG, JPEG veya WebP</label>
<input id="fastStaticFile" type="file" accept="image/png,image/jpeg,image/webp" style="max-width:100%">
<label style="display:block" for="fastStaticKey">Yerel erişim anahtarı</label>
<input id="fastStaticKey" type="password" autocomplete="off" style="max-width:100%">
<p role="status" id="fastStaticStatus" aria-live="polite">Görsel seçip üret.</p>
<div style="display:flex;gap:6px;flex-wrap:wrap">
<button id="fastStaticStart" type="button">Hızlı üret</button>
<button id="fastStaticApply" type="button" hidden>Editörde aç</button>
<button id="fastStaticClose" type="button">Kapat</button>
</div></dialog>
<script>
(() => {
  if(location.protocol!=='http:' || location.hostname!=='127.0.0.1')return;
  const get=id=>document.getElementById(id);
  const d=get('fastStaticDialog'), old=get('cleanLive'), file=get('fastStaticFile'), key=get('fastStaticKey');
  const start=get('fastStaticStart'), status=get('fastStaticStatus'), apply=get('fastStaticApply');
  const btn=document.createElement('button');btn.type='button';btn.id='fastStaticOpen';btn.textContent='Hızlı statik';
  old.after(btn);
  let result;
  btn.onclick=()=>d.showModal();
  get('fastStaticClose').onclick=()=>{key.value='';d.close();};
  d.addEventListener('close',()=>{key.value='';});
  start.onclick=async()=>{
    if(start.disabled)return;
    const image=file.files[0], token=key.value;
    if(!image||!['image/png','image/jpeg','image/webp'].includes(image.type)||!image.size||image.size>5*1024*1024){
      status.textContent='Geçerli bir görsel seç (en fazla 5 MB).';return;
    }
    if(token.length<32){status.textContent='Yerel erişim anahtarını gir.';return;}
    start.disabled=true; apply.hidden=true; result=null; key.value='';
    const begin=performance.now();
    status.textContent='Yerel CPU üretiyor…';
    try {
      const r=await fetch('/v1/generate',{method:'POST',headers:{'Content-Type':image.type,Authorization:'Bearer '+token},
        body:image,redirect:'error',cache:'no-store',signal:AbortSignal.timeout(330000)});
      if(!r.ok){
        const m=await r.json().catch(()=>({}));
        throw Error(r.status===429?'Yerel CPU meşgul. Önceki iş bitince yeniden dene.':m.error||'Üretim başarısız.');
      }
      const n=Number(r.headers.get('Content-Length'));
      if(!Number.isInteger(n)||n<28||n>8000000||r.headers.get('Content-Type')!=='model/gltf-binary')
        throw Error('Geçerli GLB alınamadı.');
      const bytes=await r.arrayBuffer();
      if(bytes.byteLength!==n)throw Error('GLB eksik.');
      result=orientRawTripo(parseForgeAiGLB(bytes));
      status.textContent='GLB hazır · '+((performance.now()-begin)/1000).toFixed(1)+' sn';
      apply.hidden=false;
    }catch(e){status.textContent=e.message;}
    finally{start.disabled=false;}
  };
  apply.onclick=()=>{if(!result)return;d.close();if(showForgeAI(result)){result=null;apply.hidden=true;}else d.showModal();};
})();
</script>`;
fs.writeFileSync(target,html.replace(tail,ui+tail),{flag:'wx'});
