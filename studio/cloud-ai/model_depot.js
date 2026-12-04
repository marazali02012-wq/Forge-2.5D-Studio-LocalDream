(()=>{
'use strict';
const el=id=>document.getElementById('fd'+id);
const dialog=document.getElementById('fd');
const view=el('Model'),image=el('Poster'),input=el('File');
const sample=JSON.parse(el('Seed').textContent);
const MiB=1024*1024,FILE_MAX=8*MiB,TOTAL_MAX=40*MiB,ITEM_MAX=24;
let dbPromise,picked=null,url=null,timer=0,busy=false,opening=0;
let camera='front';
function request(req){return new Promise((res,rej)=>{req.onsuccess=()=>res(req.result);req.onerror=()=>rej(req.error);});}
function txDone(tx){return new Promise((res,rej)=>{tx.oncomplete=res;tx.onabort=tx.onerror=()=>rej(tx.error||Error('Depo yazılamadı.'));});}
function database(){
 if(!dbPromise)dbPromise=new Promise((res,rej)=>{
  const op=indexedDB.open('forge-model-depot-v1',1);
  op.onupgradeneeded=()=>{op.result.createObjectStore('meta',{keyPath:'id'});op.result.createObjectStore('files');};
  op.onsuccess=()=>{op.result.onversionchange=()=>{op.result.close();dbPromise=null;};res(op.result);};
  op.onerror=()=>rej(op.error);op.onblocked=()=>rej(Error('Depoyu başka bir sekme kullanıyor.'));
 }).catch(e=>{dbPromise=null;throw e;});
 return dbPromise;
}
async function read(store,method,key){
 const db=await database();const tx=db.transaction(store,'readonly');
 const obj=tx.objectStore(store);return request(key===undefined?obj[method]():obj[method](key));
}
async function inspect(blob){
 if(blob.size<28||blob.size>FILE_MAX)throw Error('GLB 8 MB sınırını aşıyor veya eksik.');
 const bytes=await blob.arrayBuffer(),dv=new DataView(bytes);
 if(dv.getUint32(0,true)!==0x46546c67||dv.getUint32(4,true)!==2||dv.getUint32(8,true)!==blob.size)throw Error('Geçerli bir GLB 2.0 dosyası seç.');
 const jsonLen=dv.getUint32(12,true);
 if(dv.getUint32(16,true)!==0x4e4f534a||jsonLen<4||jsonLen>2*MiB||jsonLen%4||20+jsonLen>blob.size)throw Error('GLB başlığı geçersiz.');
 let json;
 try{json=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(new Uint8Array(bytes,20,jsonLen)));}catch{throw Error('GLB içeriği okunamadı.');}
 if(!json||json.asset?.version!=='2.0'||!Array.isArray(json.meshes)||!json.meshes.length||!Array.isArray(json.buffers)||json.buffers.length!==1||
    !Array.isArray(json.images||[])||[...json.buffers,...(json.images||[])].some(x=>!x||'uri' in x))throw Error('Ağ ve görselleri kendi içinde bulunan bir GLB seç; dış bağlantılar desteklenmez.');
 const bin=20+jsonLen;
 if(bin+8>blob.size||dv.getUint32(bin+4,true)!==0x004e4942||dv.getUint32(bin,true)+bin+8!==blob.size||
   !Number.isSafeInteger(json.buffers[0].byteLength)||json.buffers[0].byteLength<1||dv.getUint32(bin,true)-json.buffers[0].byteLength<0||dv.getUint32(bin,true)-json.buffers[0].byteLength>3)throw Error('GLB geometri verisi eksik.');
 const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
 return Array.from(hash,h=>h.toString(16).padStart(2,'0')).join('');
}
async function put(blob,name,posters=null,demo=false){
 const id=await inspect(blob),db=await database();
 const tx=db.transaction(['meta','files'],'readwrite'),done=txDone(tx);
 const meta=tx.objectStore('meta'),file=tx.objectStore('files');
 let existed=false,blocked=false;
 const get=meta.getAll();
 get.onsuccess=()=>{
  const all=get.result,prev=all.find(x=>x.id===id);
  if(prev){existed=true;if(demo&&!prev.demo)meta.put({...prev,demo:true,posters});return;}
  if(all.length>=ITEM_MAX||all.reduce((n,x)=>n+x.size,0)+blob.size>TOTAL_MAX){blocked=true;return;}
  meta.add({id,name:name.slice(0,120),size:blob.size,date:Date.now(),posters,demo});file.add(blob,id);
 };
 await done;
 if(blocked)throw Error('Depo dolu (en fazla 24 model veya 40 MB).');
 return {id,existed};
}
function status(s){el('Status').textContent=s;}
async function list(){
 const rows=(await read('meta','getAll')).sort((a,b)=>b.date-a.date);
 el('List').replaceChildren(...rows.map(m=>{
  const li=document.createElement('li'),button=document.createElement('button');
  button.type='button';button.textContent=m.name;
  button.setAttribute('aria-pressed',String(m.id===picked?.id));button.onclick=()=>run(()=>select(m));li.append(button);return li;
 }));
 return rows;
}
function resetView(){
 clearTimeout(timer);view.pause?.();view.removeAttribute('src');view.hidden=true;image.hidden=true;image.removeAttribute('src');
 if(url)URL.revokeObjectURL(url);url=null;
}
function angle(which,live=false){
 camera=which;
 for(const side of ['Front','Back'])el(side).setAttribute('aria-pressed',String((side==='Front')===(which==='front')));
 const poster=picked?.posters?.[which];
 if(poster&&!live){
  resetView();image.src=poster;image.alt=which==='front'?'Modelin ön görünümü':'Modelin arka görünümü';image.hidden=false;el('Load').textContent='Modelden alınmış görüntü.';return;
 }
 if(!url)return;
 view.cameraOrbit=which==='front'?'0deg 75deg 105%':'180deg 75deg 105%';
 view.jumpCameraToGoal?.();
}
async function show3d(){
 const seq=++opening;const m=picked;if(!m)return;resetView();
 const file=await read('files','get',m.id);
 if(!dialog.open||picked?.id!==m.id||seq!==opening)return;
 if(!file)throw Error('Depodaki dosya bulunamadı.');
 // Explicit fallback for browsers where 3D cannot initialize.
 const canvas=document.createElement('canvas'),gl=canvas.getContext('webgl2');
 if(!gl){angle(camera);el('Load').textContent='Bu tarayıcı 3D önizlemeyi çalıştıramıyor. GLB’yi indirebilirsin.';return;}
 gl.getExtension('WEBGL_lose_context')?.loseContext();
 url=URL.createObjectURL(file);view.hidden=false;view.src=url;angle(camera,true);
 el('Load').textContent='3D önizleme açılıyor…';const expected=url;
 timer=setTimeout(()=>{if(url===expected){resetView();angle(camera);el('Load').textContent='3D önizleme açılamadı. GLB’yi indirebilirsin.';}},12000);
}
view.addEventListener('load',()=>{if(!url||view.hidden)return;clearTimeout(timer);const clip=view.availableAnimations?.[0];if(clip){view.animationName=clip;view.play();}el('Load').textContent=clip?'Animasyon oynuyor. Modeli döndürmek için sürükle.':'Modeli döndürmek için sürükle.';});
view.addEventListener('error',()=>{if(!url)return;resetView();angle(camera);el('Load').textContent='3D önizleme açılamadı. GLB’yi indirebilirsin.';});
async function select(m){
 ++opening;resetView();picked=m;el('Name').textContent=m.name;el('Preview').hidden=false;camera='front';
 el('Load').textContent='';angle('front');await list();if(!m.posters)await show3d();
}
async function run(fn){
 if(busy)return;busy=true;
 try{await fn();}catch(e){status(e?.name==='QuotaExceededError'?'Tarayıcı kotası dolu; dosya kaydedilmedi.':e?.message||'Depo açılamadı.');}
 finally{busy=false;}
}
function localSampleBlob(value){const b=atob(value.split(',')[1]);return new Blob([Uint8Array.from(b,c=>c.charCodeAt(0))],{type:'model/gltf-binary'});}
el('Open').onclick=()=>{if(dialog.open)return;dialog.showModal();run(async()=>{const rows=await list();status(rows.length?'':'Henüz model yok.');});};
el('Close').onclick=()=>dialog.close();
dialog.addEventListener('close',()=>{++opening;picked=null;resetView();el('Preview').hidden=true;});
el('Add').onclick=()=>input.click();
el('Demo').hidden=!sample;
if(sample)el('Demo').onclick=()=>run(async()=>{const result=await put(localSampleBlob(sample.glb),'Kırık Mühür · Taş Sandık.glb',{front:sample.front,back:sample.back},true);status(result.existed?'Örnek zaten depoda.':'Örnek depoya kaydedildi.');await select(await read('meta','get',result.id));});
input.onchange=()=>{const file=input.files[0];input.value='';if(file)run(async()=>{const result=await put(file,file.name);status(result.existed?'Bu dosya zaten depoda.':'GLB depoya kaydedildi.');await select(await read('meta','get',result.id));});};
el('Front').onclick=()=>{++opening;angle('front',!!url);};
el('Back').onclick=()=>{++opening;angle('back',!!url);};
el('Three').onclick=()=>run(show3d);
el('Download').onclick=()=>run(async()=>{if(!picked)return;const name=picked.name,file=await read('files','get',picked.id);if(!file)throw Error('Dosya bulunamadı.');const u=URL.createObjectURL(file),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
el('Remove').onclick=()=>run(async()=>{
 if(!picked||!confirm(picked.name+' depodan silinsin mi?'))return;
 const id=picked.id,db=await database(),tx=db.transaction(['files','meta'],'readwrite'),done=txDone(tx);
 tx.objectStore('files').delete(id);tx.objectStore('meta').delete(id);await done;
 ++opening;picked=null;resetView();el('Preview').hidden=true;await list();status('Model depodan silindi.');
});
})();
