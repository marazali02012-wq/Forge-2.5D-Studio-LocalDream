{
 const el=id=>document.getElementById('f3-'+id), dialog=el('panel'), form=el('form');
 const fileInput=el('image'), key=el('key'), server=el('server'), preview=el('preview');
 const mainPilot=dialog.dataset.f3MainPilot==='1'&&location.pathname==='/3d-test/';
 const canary=mainPilot&&dialog.dataset.f3Canary==='1';
 const canaryOrigin='https://forge-upstash-relay-qa.onrender.com';
 let canarySession;
 const studioMode=mainPilot||(dialog.dataset.f3Session==='1'&&location.pathname==='/qa/studio');
 if(studioMode){
  el('settings').hidden=true;
  key.required=server.required=false;
  el('run').textContent='GLB üret';
  el('title').textContent='Forge Studio F01 · Fotoğraftan 3D';
  document.title=el('title').textContent;
  document.querySelector('header > b').textContent='FORGE STUDIO F01';
  // Only this fresh, isolated pilot entry starts with an empty scene.
  // The published root and the original edit/import controls are unchanged.
  parts=[];selected=-1;ui();refresh();
  el('file-hint').textContent='JPEG en fazla 20 MB · PNG ve WebP en fazla 5 MB';
  document.querySelector('.f3-sub').textContent='Özel üretim testi: Fotoğrafını yükle. Yeni GLB bu fotoğraftan üretilir.';
 }
 if(location.origin==='https://forge-upstash-relay-qa.onrender.com'&&location.pathname==='/qa/editor'){
  server.value=location.origin;
  el('title').textContent='Resimden 3D üret · Test';
  document.querySelector('.f3-sub').textContent='Bu ayrı test ekranıdır. Üretim yalnız geçerli test anahtarıyla çalışır.';
 }
 const run=el('run'), stop=el('stop'), clock=el('clock'), result=el('result'), download=el('download');
 const fileTypes=new Set(['image/png','image/jpeg','image/webp']);
 const uploadLimit=5*1024*1024, cameraLimit=20*1024*1024;
 let previewUrl, resultUrl, model, request, selectedFile, selection=0;
 const shrinkJpeg=async file=>{
  const image=await createImageBitmap(file,{imageOrientation:'from-image'});
  try{
   if(!image.width||!image.height||image.width*image.height>24_000_000)throw Error();
   const canvas=document.createElement('canvas');
   const scale=Math.min(1,2048/Math.max(image.width,image.height));
   canvas.width=Math.max(1,Math.round(image.width*scale));
   canvas.height=Math.max(1,Math.round(image.height*scale));
   const ctx=canvas.getContext('2d',{alpha:false});
   if(!ctx)throw Error();
   ctx.drawImage(image,0,0,canvas.width,canvas.height);
   try{
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',0.86));
    if(!blob||blob.type!=='image/jpeg'||!blob.size||blob.size>uploadLimit)throw Error();
    return new File([blob],file.name,{type:'image/jpeg'});
   }finally{canvas.width=canvas.height=1}
  }finally{image.close()}
 };
 const setStatus=(value,kind='')=>{el('state').textContent=value;el('state').dataset.kind=kind};
 const clearResult=()=>{
  if(resultUrl)URL.revokeObjectURL(resultUrl);
  resultUrl=undefined;model=undefined;download.removeAttribute('href');result.hidden=true;
 };
 const clearPreview=()=>{
  if(previewUrl)URL.revokeObjectURL(previewUrl);
  previewUrl=undefined;preview.removeAttribute('src');preview.hidden=true;
 };
 const format=(ms)=>{
  const sec=Math.floor(ms/1000);
  return Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0');
 };
 const abort=reason=>{if(request){request.reason=reason;request.controller.abort()}};
 const rejectFile=file=>!fileTypes.has(file.type)||!file.size||file.size>uploadLimit;
 const resetSelection=()=>{
  selection++;selectedFile=undefined;run.disabled=false;
  fileInput.value='';key.value='';clearPreview();clearResult();clock.hidden=true;
 };
 $('forgeAiGenerate').onclick=()=>{
  if(forgeAiBusy||request||dialog.open)return;
  setStatus('Dosya seçerek başla.');dialog.showModal();
 };
 el('close').onclick=()=>dialog.close();
 dialog.addEventListener('close',()=>{abort('closed');resetSelection()});
 stop.onclick=()=>abort('manual');
 preview.onerror=()=>clearPreview();
 fileInput.onchange=async()=>{
  const id=++selection;
  selectedFile=undefined;clearPreview();clearResult();clock.hidden=true;run.disabled=false;
  const file=fileInput.files[0];if(!file){setStatus('Dosya seçerek başla.');return}
  const largeCamera=studioMode&&file.type==='image/jpeg'&&file.size>uploadLimit&&file.size<=cameraLimit;
  if(rejectFile(file)&&!largeCamera){
   fileInput.value='';setStatus(studioMode?'PNG/WebP en fazla 5 MB, JPEG fotoğraf en fazla 20 MB olabilir.':'PNG, JPEG veya WebP seç. Dosya en fazla 5 MB olabilir.','error');return;
  }
  let candidate=file;
  if(largeCamera){
   run.disabled=true;setStatus('Büyük fotoğraf cihazında hazırlanıyor…');
   try{candidate=await shrinkJpeg(file)}
   catch{
    if(id===selection){fileInput.value='';run.disabled=false;setStatus('Fotoğraf hazırlanamadı. Daha küçük bir JPEG seç.','error')}
    return;
   }
   if(id!==selection||!dialog.open)return;
   run.disabled=false;
  }
  selectedFile=candidate;previewUrl=URL.createObjectURL(candidate);preview.src=previewUrl;preview.hidden=false;
  setStatus(largeCamera?'Fotoğraf hazır. GLB üret düğmesine bas.':studioMode?'Görsel seçildi. GLB üret düğmesine bas.':'Görsel seçildi. Bağlantıyı kontrol et ve GLB üret.');
 };
 el('open').onclick=()=>{
  if(!model)return;
  if(showForgeAI(model))dialog.close();
 };
 form.onsubmit=async event=>{
  event.preventDefault();
  if(request||forgeAiBusy)return;
  if(canary&&!canarySession){setStatus('Bu üretim testi için özel davet bağlantısını aç.','error');return}
  const file=selectedFile;if(!file||rejectFile(file)){setStatus('Önce geçerli bir görsel seç.','error');return}
  let url;
  try {
   url=new URL(canary?canaryOrigin:studioMode?location.origin:server.value.trim());
   if(url.username||url.password||url.search||url.hash||url.pathname!=='/'||
      !(url.protocol==='https:'||url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname)))throw Error();
  }catch{setStatus('Sunucunun kök HTTPS adresini gir.','error');return}
  let token=key.value.trim();
  if(!studioMode&&(!token||token.length>128||!/^[\x21-\x7e]+$/.test(token))){setStatus('Geçerli bir erişim anahtarı gir.','error');return}
  clearResult();key.value='';
  const pending={controller:new AbortController(),reason:''};
  request=pending;forgeAiBusy=true;
  run.disabled=fileInput.disabled=server.disabled=key.disabled=$('forgeRigGenerate').disabled=true;
  stop.hidden=false;clock.hidden=false;
  const start=performance.now();
  const tick=()=>{clock.textContent='Geçen süre: '+format(performance.now()-start)+' / 4:30'};
  tick();
  const interval=setInterval(tick,1000),timer=setTimeout(()=>abort('timeout'),270000);
  setStatus('İstek gönderiliyor. Sunucu sonucu bekleniyor.');
  try{
   const headers={'Content-Type':file.type};
   if(canary)headers.Authorization='ForgeSession '+canarySession;
   else if(!studioMode)headers.Authorization='Bearer '+token;
   const route=canary?'/canary/generate':mainPilot?'/forge-ai/generate':'/v1/generate';
   const response=await fetch(url.origin+route,{method:'POST',headers,body:file,signal:pending.controller.signal,credentials:studioMode&&!canary?'same-origin':'omit',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer'});
   if(canary&&[200,401,502,504].includes(response.status))canarySession=undefined;
   if(!response.ok){
    const errors={400:'Sunucu görseli kabul etmedi.',401:studioMode?'Test oturumu sona erdi veya kullanıldı.':'Erişim anahtarı kabul edilmedi.',403:'Bu Forge bağlantısına izin verilmedi.',413:'Görsel sunucu sınırını aşıyor.',415:'Sunucu bu dosya biçimini kabul etmiyor.',429:'Motor meşgul. İstek sıraya alınmadı.',502:'Üretim motoru geçerli GLB döndürmedi.',503:'Motor çevrimdışı. İstek sıraya alınmadı.',504:'Motor süre sınırında sonuç veremedi.'};
    throw Error(errors[response.status]||'Sunucu sonuç vermedi (HTTP '+response.status+').');
   }
   if(response.headers.get('Content-Type')?.split(';')[0]!=='model/gltf-binary')throw Error('Sunucu GLB göndermedi.');
   const length=Number(response.headers.get('Content-Length'));
   if(!Number.isSafeInteger(length)||length<28||length>8_000_000||!response.body)throw Error('GLB boyutu geçersiz.');
   const reader=response.body.getReader(),bytes=new Uint8Array(length);
   let offset=0;
   for(;;){
    const {done,value}=await reader.read();if(done)break;
    if(offset+value.length>length){await reader.cancel();throw Error('GLB boyutu sunucu bilgisiyle eşleşmedi.')}
    bytes.set(value,offset);offset+=value.length;
   }
   if(offset!==length)throw Error('GLB dosyası eksik.');
   if(studioMode){
    const expected=response.headers.get('X-Forge-GLB-SHA256');
    if(!expected||!/^[a-f0-9]{64}$/.test(expected)||!globalThis.crypto?.subtle)
     throw Error('GLB bütünlüğü doğrulanamadı.');
    const digest=await crypto.subtle.digest('SHA-256',bytes);
    const actual=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');
    if(actual!==expected)throw Error('İndirilen GLB sunucu çıktısıyla eşleşmedi.');
   }
   if(pending.controller.signal.aborted||!dialog.open)return;
   model=orientRawTripo(parseForgeAiGLB(bytes.buffer));
   resultUrl=URL.createObjectURL(new Blob([bytes],{type:'model/gltf-binary'}));
   download.href=resultUrl;result.hidden=false;
   setStatus('GLB hazır · '+Math.round(length/1024)+' KB');
  }catch(error){
   if(dialog.open){
    const reason=pending.reason;
    setStatus(reason==='timeout'?'4 dakika 30 saniyede sonuç alınamadı. Mevcut model korundu.':
      reason==='manual'?'Bekleme durduruldu. Sunucudaki iş hemen durmayabilir.':
      error instanceof TypeError?(studioMode?'Üretim hizmetine bağlanılamadı.':'Bağlantı kurulamadı. HTTPS adresini kontrol et.'):error.message,'error');
   }
  }finally{
   token='';clearTimeout(timer);clearInterval(interval);
   if(dialog.open)tick();
   request=undefined;forgeAiBusy=false;stop.hidden=true;
   run.disabled=fileInput.disabled=server.disabled=key.disabled=$('forgeRigGenerate').disabled=false;
  }
 };
 if(studioMode)queueMicrotask(async()=>{
  $('forgeAiGenerate').click();
  if(!mainPilot)return;
  let m=/^#forge-pilot=([a-f0-9]{64})$/.exec(location.hash);
  if(!m){
   if(canary)setStatus('Bu üretim testi için özel davet bağlantısını aç.');
   return;
  }
  history.replaceState(null,'',location.pathname+location.search);
  setStatus('Özel Studio erişimi açılıyor.');
  fileInput.disabled=run.disabled=true;
  try{
   const endpoint=canary?canaryOrigin+'/canary/session':'/forge-ai/session';
   const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'text/plain'},body:m[1],redirect:'error',cache:'no-store',credentials:canary?'omit':'same-origin',referrerPolicy:'no-referrer'});
   if(r.status!==(canary?200:204))throw Error();
   if(canary){
    const session=await r.text();
    if(!/^[a-f0-9]{64}$/.test(session))throw Error();
    canarySession=session;
   }
   setStatus('Dosya seçerek başla.');
  }catch{setStatus('Test bağlantısının süresi doldu veya kullanıldı.','error')}
  finally{m=null;fileInput.disabled=run.disabled=false}
 });
}
