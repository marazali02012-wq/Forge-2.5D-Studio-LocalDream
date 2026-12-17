import { decodeImage, convertImage, saveImage, removeBackground, saveToGallery, listGallery, deleteFromGallery } from './assets.mjs';

const categories = [
  ['portrait', 'Minyon / karakter portresi', 'Tek karakter, okunaklı yüz ve siluet; arka planı tarif edebilirsin.', 'minyon veya fantastik karakter portresi, tek karakter, okunaklı siluet'],
  ['card', 'Fantastik oyun kartı', 'Kart görseli taslağı; okunaklı yazı ve oyun istatistikleri ayrıca eklenmelidir.', 'fantastik oyun kartı taslağı, yazısız, düzenli portre ve başlık alanı'],
  ['frame', 'Kart çerçevesi', 'Merkezi ve dışı düz renk iste. Gerçek şeffaflık motor tarafından garanti edilmez.', 'oyun kartı çerçevesi, simetrik, boş merkez ve dışı tek renk, yazısız'],
  ['equipment', 'Silah / ekipman', 'Nesneyi tek başına ve belirgin dış hatlarla tarif et.', 'fantastik oyun ekipmanı, tek nesne, temiz dış hat'],
  ['arena', 'Savaş alanı', 'Kart yuvaları ve hedef alanları için kalan boşluğu tarif et.', 'oyun savaş alanı, çevre ayrıntıları, oyun yuvalarına ayrılmış okunaklı boşluk'],
  ['effect', 'Büyü / saldırı efekti', 'Hareketi ve etki merkezini tarif et. Çıktı tek karedir.', 'fantastik büyü veya saldırı efekti, tek görsel, yerel ve belirgin etki'],
  ['icon', 'Oyun simgesi', 'Telefon boyutunda okunması için karmaşıklığı azalt.', 'oyun simgesi, tek şekil, yüksek kontrast, yazısız'],
  ['background', 'Arka plan', 'Katmanlar, ortam ve ışık yönü belirt.', 'oyun arka planı, belirgin derinlik katmanları, yazısız'],
  ['sprites', 'Sprite sheet', 'Kare sayısı ve düzeni yaz. Motordan hizalama veya kare tutarlılığı garantisi yoktur.', 'oyun sprite sheet taslağı, eşit hücreler, boşluklu düzen, aynı karakter']
];
const examples = [
  ["zirhli-savasci", "portrait", "Zırhlı savaşçı", "Zırhlı fantastik savaşçı: ay ışığında taş köprüde duran yaşlı nehir muhafızı, turkuaz pelerin, bronz kalkan. Yüzü açık, göğüsten yukarı, okunaklı siluet, tek karakter, oyun kartı illüstrasyonu, yazı yok.", "Armored fantasy warrior, an elderly river guard standing on a moonlit stone bridge, wearing a turquoise cloak and holding a bronze shield. Uncovered face, chest-up portrait, clear silhouette, a single character, game card illustration, no text."],
  ["ates-buyucusu", "portrait", "Ateş büyücüsü", "Ateş büyücüsü: kızıl cüppeli tek fantastik büyücü, bir elinde küçük parlak turuncu alev, yüz ve el net, koyu taş arka plan, okunaklı kart portresi, yazı yok.", "Fire mage, a single fantasy mage in a red robe holding a small bright orange flame in one hand. Clear face and hand, dark stone background, readable card portrait, no text."],
  ["efsanevi-cerceve", "frame", "Efsanevi çerçeve", "Boş efsanevi oyun kartı çerçevesi: ince simetrik bronz kenar, köşelerde turkuaz dalga bezemesi, düz ve tamamen boş orta alan. Tek çerçeve, düz önden, kenarları kırpılmasın; insan, nesne ve yazı yok.", "An empty legendary game card frame. Thin symmetrical bronze border, turquoise wave decorations in the corners, flat and completely empty central area. One frame, straight front view, all edges visible and uncropped; no people, no objects, no text."],
  ["buyulu-kilic", "equipment", "Büyülü kılıç", "Büyülü kılıç: tek gümüş uzun kılıç, turkuaz parlayan ince bir rün çizgisi ve bronz kabza. Kılıç bütünüyle görünsün, sade koyu arka plan, oyun eşyası çizimi, kimse tutmuyor, yazı yok.", "Enchanted sword, one silver longsword with a thin glowing turquoise rune line and a bronze hilt. Show the whole sword, plain dark background, game item illustration, no person holding it, no text."],
  ["savas-alani", "arena", "Savaş alanı", "Fantastik savaş alanı: tam tepeden bakışla antik taş köprü avlusu, iki takım için üçer simetrik ve boş kart alanı, serin nehir ve sıcak taş, kart veya yazı yok.", "Fantasy battlefield, a strictly top-down view of an ancient stone bridge courtyard with three symmetrical clear card positions for each of two teams. Cool river water and warm stone, no cards or text."],
];
const field = id => document.getElementById(id);
const provider = field('provider'), model = field('model'), category = field('category'), status = field('status');
const form = field('generation'), submit = field('generate'), cancel = field('cancel'), fallback = field('fallback');
const retry = field('retry-capabilities'), reference = field('reference'), info = field('provider-information');
let providers = [], job = null, batchStop = false, request = null;
const lastSent = new Map();
const fallbackConsent=field('fallback-consent');
const engineState=new Map();
const images = new Map();
let generatedId = 0;
const MAX_RESULTS = 12;
const formats = new Set(['image/png', 'image/jpeg', 'image/webp']);
const constrained = (v, min, max, fallback) => Number.isFinite(Number(v)) ? Math.floor(Math.max(min, Math.min(max, Number(v)))) : fallback;
function setStatus(message = '', error = false) {
  status.textContent = message;
  status.classList.toggle('error', error);
}
const makeOption = (v,t) => new Option(t,v);
function setOptions(select, specs) {
  select.replaceChildren(...specs.map(([v,t]) => makeOption(v,t)));
}
setOptions(category, categories.map(x=>x.slice(0,2)));
setOptions(field('prompt-example'),[['','Örnek seç…'],...examples.map(([id,,label])=>[id,label])]);
function syncExamples(){
  const writable=!field('prompt').value.trim()&&!field('prompt-en').value.trim();
  const button=field('insert-example');
  button.disabled=!!job || !field('prompt-example').value || !writable;
  button.title=writable?'':'Mevcut komutları korumak için önce iki alanı da temizle.';
  field('prompt-en').required=field('render-en').checked;
}
for(const id of ['prompt','prompt-en']) field(id).addEventListener('input',syncExamples);
field('prompt-example').addEventListener('change',syncExamples);
field('render-en').addEventListener('change',syncExamples);
field('insert-example').addEventListener('click',()=>{
  const match=examples.find(x=>x[0]===field('prompt-example').value);
  if(!match || field('prompt').value.trim() || field('prompt-en').value.trim()) return;
  const [,categoryId,,tr,en]=match;
  category.value=categoryId;
  field('prompt').value=tr;
  field('prompt-en').value=en;
  syncCategory();syncExamples();
});


function syncCategory() {
  field('tip').textContent = categories.find(x=>x[0]===category.value)?.[2] || '';
}
category.addEventListener('change', syncCategory);
syncCategory();
const getProvider = () => providers.find(x=>x.id===provider.value);
function alternatives() { return providers.filter(p=>p.available&&p.id!==provider.value); }
const dimsFit = (p,w,h) => {
  const max=constrained(p.maxSide,128,2048,768), min=constrained(p.minSide,128,max,256), step=constrained(p.step,1,256,64);
  return [w,h].every(v=>Number.isInteger(v)&&v>=min&&v<=max&&(v-min)%step===0) &&
    !(p.maxPixels && w*h>p.maxPixels);
};
function exactAlternate(original,width,height,hasSeed,hasReference){
  if(!original || original.manualOnly || hasReference) return null;
  for(const p of providers){
    if(!p.available||p.manualOnly||p.id===original.id||p.verifiedFree!==true||!dimsFit(p,width,height)||(hasSeed && p.seed!==true)) continue;
    const m=p.models.find(v=>v.verifiedFree===true);
    if(m) return {p,m};
  }
  return null;
}
function eligibleNow() {
  return exactAlternate(getProvider(),field('width').valueAsNumber,field('height').valueAsNumber,
    Number.isFinite(field('seed').valueAsNumber),!!reference.files[0]);
}
const cpuCaveat = 'Komuta uyum garanti değil; oyun görseli için denetle.';
let consentTarget='';
function syncConsent(){
  const next=eligibleNow(), id=next ? next.p.id+':'+next.m.id : '';
  if(id!==consentTarget) fallbackConsent.checked=false;
  consentTarget=id;
  field('fallback-consent-area').hidden=!next;
  fallbackConsent.disabled=!!job;
  field('fallback-disclosure').textContent=next
    ? 'Kota nedeniyle ilk istek kabul edilmezse komut '+next.p.label+' / '+next.m.label+' hizmetine de gönderilir. Referans dosyası gönderilmez.'+(next.p.id==='cpu'?' '+cpuCaveat:'')
    : '';
}
for(const id of ['width','height','seed','reference']) field(id).addEventListener('input',syncConsent);
function updateProvider() {
  const p = getProvider();
  const available = !!p?.available;
  const models = p?.models || [];
  const currentModel=model.value;
  setOptions(model, models.length ? models.map(m=>[m.id,m.label]) : [['', 'Varsayılan']]);
  if(models.some(m=>m.id===currentModel)) model.value=currentModel;
  field('seed-area').hidden=p?.seed===false;
  field('seed-tip').hidden=p?.seed===false;
  if(p?.seed===false) field('seed').value='';
  model.disabled = !available || !!job || models.length===0;
  provider.disabled = !!job || providers.length===0;
  submit.disabled = !available || !!job;
  const max = p ? constrained(p.maxSide,128,2048,768) : 768;
  const min = p ? constrained(p.minSide,128,max,256) : 256;
  const step = p ? constrained(p.step,1,256,64) : 64;
  const safeMax = min+Math.floor((max-min)/step)*step;
  for(const id of ['width','height']){
    const input = field(id);
    input.min=String(min);
    input.max=String(safeMax);
    input.step=String(step);
    const prev=input.valueAsNumber;
    if(Number.isFinite(prev) && (prev<min || prev>safeMax || (prev-min)%step!==0))
      input.value=String(min+Math.floor((Math.max(min,Math.min(prev,safeMax))-min)/step)*step);
  }
  const exact=p?.manualOnly === true && p.exactSize?.[0]===512 && p.exactSize?.[1]===768;
  field('width').readOnly=field('height').readOnly=exact;
  if(exact){field('width').value='512';field('height').value='768';field('count').value='1';}
  field('count').disabled=!!job || exact;
  field('reference-area').hidden = !(available && p.reference === true);
  if(field('reference-area').hidden) reference.value='';
  const advertised=engineState.get(p?.id)||p;
  const remaining=Number.isSafeInteger(advertised?.remaining)&&advertised.remaining>=0 ? 'Bildirilen kalan kota: '+advertised.remaining+'.' : 'Motor kotası: bilinmiyor.';
  const cooldown=Number.isFinite(advertised?.cooldownUntil) ? Math.max(0,Math.ceil((advertised.cooldownUntil-Date.now())/1000)) : 0;
  info.textContent = p ? (p.available
    ? [p.id==='cpu'?cpuCaveat:'', exact?'Manuel QA · 512 × 768 · tek deneme. Otomatik geçiş yok.':'',p.reason || 'Motor kullanıma açık. Kota sunucu tarafından uygulanır.',p.waitSeconds>0 ? 'İstekler arası panel beklemesi: '+p.waitSeconds+' sn.' : '', 'En uzun kenar: '+safeMax+' px.',remaining,cooldown>0?'Son bildirilen bekleme: '+cooldown+' sn.':'',p.id==='pollinations'?'Pollinations filigranı bulunabilir; indirilen görselde korunur. Bu motorda tohum ve referans desteklenmez.':''].filter(Boolean).join(' ')
    : p.reason || 'Bu motor hazır değil.')
    : 'Kullanılabilir motor bulunamadı.';
  syncConsent();
}
provider.addEventListener('change', () => {
  reference.value='';
  fallbackConsent.checked=false;
  fallback.hidden=true;
  setStatus();
  updateProvider();
});

async function loadCapabilities() {
  retry.hidden = true;
  submit.disabled = true;
  info.textContent='Motorlar kontrol ediliyor…';
  try{
    const res = await fetch('/api/capabilities', {headers:{Accept:'application/json'},cache:'no-store',signal:AbortSignal.timeout(12000)});
    if(!res.ok) throw new Error('Motor bilgisi HTTP '+res.status+' ile döndü.');
    const data=await res.json();
    if(!Array.isArray(data.providers)) throw new Error('Motor bilgisi okunamadı.');
    engineState.clear();
    providers=data.providers.filter(p=>p && typeof p.id==='string' && typeof p.label==='string').map(p=>({...p,
      label:p.id==='cpu'?'Yerel CPU taslak (deneysel)':p.label,
      available:p.available===true,
      models:Array.isArray(p.models)?p.models.filter(m=>m&&typeof m.id==='string'&&typeof m.label==='string'):[],
      waitSeconds:constrained(p.waitSeconds,0,600,0)
    }));
    const previous=provider.value;
    setOptions(provider,providers.map(p=>[p.id,p.available?p.label:p.label+' · Kapalı']));
    provider.value=(providers.find(p=>p.id===previous)?.id || providers.find(p=>p.available)?.id || providers[0]?.id || '');
    updateProvider();
    if(!providers.some(p=>p.available)) retry.hidden=false;
  }catch(e){
    providers=[];
    updateProvider();
    info.textContent='Motor bilgisi alınamadı. Sunucuya ulaşılamadı veya yapılandırma eksik.';
    retry.hidden=false;
  }
}
retry.addEventListener('click',loadCapabilities);
fallback.addEventListener('click',()=>{
  const alt=alternatives()[0];
  if(!alt) return;
  provider.value=alt.id;
  provider.dispatchEvent(new Event('change'));
  setStatus(alt.label+' seçildi. İstek gönderilmedi; üretmek için düğmeye bas.');
  provider.focus();
});
function controls(active){
  for(const id of ['category','prompt','width','height','seed','count','reference','prompt-en','render-en','prompt-example']) field(id).disabled=active;
  cancel.hidden=!active;
  cancel.disabled=false;
  retry.disabled=active;
  syncExamples();
  updateProvider();
}
const sleep = (ms,signal) => new Promise((resolve,reject)=>{
  if(signal.aborted){reject(signal.reason);return;}
  const abort=()=>{clearTimeout(timer); reject(signal.reason);};
  const timer=setTimeout(()=>{signal.removeEventListener('abort',abort);resolve();},ms);
  signal.addEventListener('abort',abort,{once:true});
});
async function waitQuota(providerInfo,signal,i,count){
  const until=Math.max((lastSent.get(providerInfo.id)||0)+providerInfo.waitSeconds*1000,engineState.get(providerInfo.id)?.cooldownUntil||0);
  while(until>Date.now()){
    const left=Math.ceil((until-Date.now())/1000);
    setStatus(`${i+1}/${count}: motorun istek aralığı için ${left} sn bekleniyor.`);
    await sleep(Math.min(1000,Math.max(1,until-Date.now())),signal);
  }
  if(signal.aborted) throw signal.reason;
}
function fileData(file){
  return new Promise((yes,no)=>{
    const reader=new FileReader();
    reader.onload=()=>yes(String(reader.result));
    reader.onerror=()=>no(new Error('Referans dosyası okunamadı.'));
    reader.readAsDataURL(file);
  });
}
cancel.addEventListener('click',()=>{
  batchStop=true;
  job?.abort(new DOMException('Durduruldu.','AbortError'));
  request?.abort(new DOMException('Durduruldu.','AbortError'));
  cancel.disabled=true;
  setStatus('Durduruluyor. Sunucuya ulaşmış istek tamamlanabilir ve kotaya sayılabilir.');
});

function outputPress(button,action){
  button.addEventListener('click',async()=>{
    button.disabled=true;
    try { await action(); }catch(e){setStatus(e?.message || 'Çıktı işlemi yapılamadı.',true);}
    finally{button.disabled=false;}
  });
}
const resultButton=t=>{const btn=document.createElement('button');btn.type='button';btn.textContent=t;return btn;};
function resultItem(blob, data, savedId){
  const gallery=field('gallery');
  const preview=document.createElement('article');
  preview.className='result';
  const original=URL.createObjectURL(blob);
  const image=document.createElement('img');image.alt=data.category || 'Üretilen 2D görsel';image.loading='lazy';image.src=original;
  preview.append(image);
  const h=document.createElement('h3');h.textContent=data.category || 'Kaydedilmiş görsel';preview.append(h);
  const details=document.createElement('p');
  details.textContent=[
    data.width&&data.height ? data.width+' × '+data.height+' px':'',
    data.width&&data.height&&data.requestedWidth&&(data.width!==data.requestedWidth||data.height!==data.requestedHeight) ? 'İstenen: '+data.requestedWidth+' × '+data.requestedHeight+' px' : '',
    data.provider, data.model, data.seed!=null?'İstenen tohum: '+data.seed:'',
    data.elapsed!=null?(data.elapsed/1000).toFixed(1).replace('.',',')+' sn':'',
    blob.type.replace('image/','').toUpperCase()
  ].filter(Boolean).join(' · ');
  preview.append(details);
  const toolbar=document.createElement('div');toolbar.className='output-actions';
  const baseName=data.filename || 'forge-studio-'+ Date.now();
  let current=blob, objectUrl=original;
  const mini=resultButton('Kart boyutunda incele');
  mini.setAttribute('aria-expanded','false');
  const inset=document.createElement('div');
  inset.className='card-fit';
  inset.hidden=true;
  const insetImage=document.createElement('img');
  insetImage.alt='Üretilen görselin yaklaşık kart boyutundaki önizlemesi';
  const insetTip=document.createElement('p');
  insetTip.textContent='Yaklaşık 96 × 144 px. Yüz, silah ve kontrast küçük boyutta seçiliyor mu? Bu önizleme dosyayı kırpmaz veya değiştirmez.';
  inset.append(insetImage,insetTip);
  mini.addEventListener('click',()=>{
    inset.hidden=!inset.hidden;
    mini.setAttribute('aria-expanded',String(!inset.hidden));
    if(!inset.hidden) insetImage.src=objectUrl;
  });
  toolbar.append(mini);
  const preserveOriginal=data.providerId==='cf-klein-qa';
  if(preserveOriginal){
    const ext=({'image/png':'png','image/webp':'webp','image/jpeg':'jpg'})[blob.type];
    const button=resultButton('Orijinal görseli indir');
    outputPress(button,()=>saveImage(blob,baseName.replace(/\.(png|webp|jpe?g)$/i,'')+'.'+ext));
    toolbar.append(button);
  }
  for(const fmt of preserveOriginal?[]:['png','webp']){
    const button=resultButton((fmt==='webp'?'WebP':'PNG')+' indir');
    outputPress(button,async()=>{ saveImage(await convertImage(current,fmt),baseName.replace(/\.(png|webp|jpe?g)$/i,'')+'.'+fmt);});
    toolbar.append(button);
  }
  const keepWatermark=data.providerId==='pollinations' || /pollinations/i.test(data.provider || '');
  const cut=resultButton('Düz fonu kaldır');
  cut.title='Yalnızca kenara bağlı, yakın renkteki düz fon için yerel araç; yapay zekâ maskesi değil.';
  outputPress(cut, async()=>{
    current=await removeBackground(blob,{tolerance:40});
    URL.revokeObjectURL(objectUrl);objectUrl=URL.createObjectURL(current);
    image.src=objectUrl;
    if(!inset.hidden) insetImage.src=objectUrl;
    setStatus('Kenar bağlantılı düz fon işlendi. Sonucu kontrol et, sonra PNG olarak indir.');
  });
  if(!keepWatermark&&!preserveOriginal) toolbar.append(cut);
  if(savedId!=null){
    const remove=resultButton('Bu cihazdan sil');
    outputPress(remove,async()=>{await deleteFromGallery(savedId);dispose();});
    toolbar.append(remove);
  }else{
    const save=resultButton('Bu cihaza kaydet');
    outputPress(save,async()=>{
      const record=await saveToGallery(current,{...data,filename:baseName});
      if(record?.id!=null){
        const remove=resultButton('Bu cihazdan sil');
        outputPress(remove,async()=>{await deleteFromGallery(record.id);remove.remove();toolbar.append(save);setStatus('Kayıt bu cihazdan silindi. Görsel önizlemesi açık.');});
        save.replaceWith(remove);
      }
      setStatus('Görsel bu tarayıcının yerel galerisine kaydedildi.');
    });
    toolbar.append(save);
  }
  preview.append(toolbar,inset);
  function dispose(){
    URL.revokeObjectURL(objectUrl);
    images.delete(preview);
    preview.remove();
    field('empty-gallery').hidden=gallery.childElementCount>0;
  }
  images.set(preview,dispose);
  gallery.prepend(preview);
  while(images.size>MAX_RESULTS){images.values().next().value();}
  field('empty-gallery').hidden=true;
}

form.addEventListener('submit',async(e)=>{
  e.preventDefault();
  if(job || !form.reportValidity()) return;
  const p=getProvider();
  if(!p?.available){setStatus('Önce kullanılabilir bir motor seç.',true);return;}
  const desc=field('prompt').value.trim(), cat=categories.find(x=>x[0]===category.value);
  if(!desc){setStatus('Görseli tarif eden bir komut yaz.',true);field('prompt').focus();return;}
  const width=field('width').valueAsNumber,height=field('height').valueAsNumber,baseSeed=field('seed').valueAsNumber;
  if(p.maxPixels && width*height>p.maxPixels){setStatus('Bu çözünürlük motorun toplam piksel sınırını aşıyor.',true);return;}
  const selectedModel=model.value, count=p.manualOnly ? 1 : Number(field('count').value);
  const useEnglish=field('render-en').checked, english=field('prompt-en').value.trim();
  if(useEnglish&&!english){setStatus('İngilizce üretim komutunu yaz veya Türkçe gönderimi seç.',true);return;}
  let prompt=useEnglish ? english : desc;
  // Keep Turkish prompt exactly as written and add the chosen genre constraint only.
  const encoder=new TextEncoder();
  if(encoder.encode(prompt).length>1600){setStatus('Komut çok uzun. En fazla 1600 UTF-8 bayt kullanabilirsin.',true);return;}
  const withCategory=desc+' · '+cat[3];
  if(!useEnglish&&encoder.encode(withCategory).length<=1600) prompt=withCategory;
  let file=p.reference===true ? reference.files[0] : null;
  if(file && (!formats.has(file.type)||file.size>2*1024*1024)){setStatus('Referans PNG, JPEG veya WebP ve en fazla 2 MB olmalı.',true);return;}
  const approvedAlt=fallbackConsent.checked ? exactAlternate(p,width,height,Number.isFinite(baseSeed),!!file) : null;
  batchStop=false;job=new AbortController();const signal=job.signal;
  fallback.hidden=true;
  controls(true);
  let done=0, switched=false;
  try {
    const encoded=file ? await fileData(file) : undefined;
    for(let i=0;i<count;i++){
      let response,seed,started,active=p,activeModel=selectedModel;
      for(;;){
        await waitQuota(active,signal,i,count);
        setStatus(`${i+1}/${count}: ${active.label} görseli üretiyor…`);
        started=performance.now();
        seed=active.seed===true ? Number.isFinite(baseSeed)?(baseSeed+i)%2147483648:crypto.getRandomValues(new Uint32Array(1))[0] % 2147483648 : undefined;
        request=new AbortController();
        const callSignal=AbortSignal.any([signal,request.signal,AbortSignal.timeout(120000)]);
        lastSent.set(active.id,Date.now());
        response=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json',Accept:'image/png,image/webp,image/jpeg'},
          body:JSON.stringify({provider:active.id,prompt,width,height,seed,...(activeModel?{model:activeModel}:{}),...(encoded?{reference:encoded}:{})}),
          signal:callSignal,cache:'no-store'});
        if(response.ok) break;
        let err=null;
        try{err=await response.json();}catch{}
        const retryAfter=response.headers.get('Retry-After');
        const waitSeconds=retryAfter!==null && /^\d+$/.test(retryAfter) ? Number(retryAfter) : null;
        const remaining=Number.isSafeInteger(err?.remaining)&&err.remaining>=0?err.remaining:undefined;
        if(waitSeconds!==null||remaining!==undefined){
          engineState.set(active.id,{...(engineState.get(active.id)||active),...(remaining!==undefined?{remaining}:{}),
            ...(waitSeconds!==null?{cooldownUntil:Date.now()+waitSeconds*1000}:{})});
        }
        const allowed=response.status===429 && err?.fallbackAllowed===true && ['QUOTA_EXHAUSTED_PRE_ACCEPTANCE','LOCAL_RATE_LIMIT'].includes(err?.code);
        if(allowed && approvedAlt && !switched && !encoded && !signal.aborted){
          switched=true;active=approvedAlt.p;activeModel=approvedAlt.m.id;
          setStatus('Ücretsiz kota doldu. Onaylanan alternatif kullanılıyor: '+active.label+'.');
          continue;
        }
        const problem=response.status===429
          ? allowed?(err?.code==='LOCAL_RATE_LIMIT'?'Yerel bekleme süresi nedeniyle istek motora iletilmedi.':'Motor ücretsiz kota nedeniyle isteği kabul etmedi.'):'Motor istek sınırı döndürdü; ücretsiz kota durumu doğrulanmadı.'
          : 'Üretim başarısız (HTTP '+response.status+').';
        const explanation=typeof err?.error==='string' ? err.error.slice(0,350) : '';
        throw new Error([problem,explanation,waitSeconds!==null?'Bildirilen bekleme: '+waitSeconds+' sn.':'',
          remaining!==undefined?'Bildirilen kalan kota: '+remaining+'.':''].filter(Boolean).join(' '));
      }
      const blob=await response.blob();
      if(!formats.has(blob.type)) throw new Error('Motor görsel yerine beklenmeyen bir yanıt verdi.');
      const decoded=await decodeImage(blob);
      const real={width:decoded.width,height:decoded.height};decoded.close();
      if(signal.aborted) throw signal.reason;
      let modelName=response.headers.get('X-Forge-Model') || response.headers.get('X-Model') || active.models.find(m=>m.id===activeModel)?.label || activeModel;
      resultItem(blob,{...real,requestedWidth:width,requestedHeight:height,prompt:desc,provider:active.label,providerId:active.id,model:modelName,elapsed:performance.now()-started,seed,category:cat[1]});
      done++;
    }
    setStatus(`${done} görsel üretildi${switched?' · alternatif: '+approvedAlt.p.label:''}. Çıktılardan indirebilir veya bu cihaza kaydedebilirsin.`);
  }catch(e){
    const msg=batchStop ? 'Durduruldu. Sunucuya ulaşmış istek kotaya sayılabilir.' : e?.name==='TimeoutError' ? 'Motor zamanında yanıt vermedi. İstek motor tarafında tamamlanmış olabilir.' : e?.message || 'Üretim isteği tamamlanamadı.';
    setStatus((done?done+' görsel hazır. ':'')+msg,!batchStop);
    fallback.hidden=batchStop || alternatives().length===0;
  }finally{
    request=null;job=null;controls(false);
  }
});

async function showSaved() {
  try{
    const records=await listGallery();
    for(const item of records.slice(0,6).reverse()){
      if(item.blob instanceof Blob) resultItem(item.blob,item,item.id);
    }
  }catch{}
}
loadCapabilities();
showSaved();
