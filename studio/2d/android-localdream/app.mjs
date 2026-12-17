const el=id=>document.getElementById(id);
const key=location.hash.slice(1), status=el('status');
const input=el('prompt'), probe=el('probe'), render=el('render'), output=el('out');
const valid=/^[0-9a-f]{48}$/.test(key);
let currentUrl='',currentImage=null,busy=false;
if(valid)history.replaceState(null,'',location.pathname);
status.textContent=valid?'Komut yaz; istersen önce modelin yanıtını kontrol et.':'Termux’un gösterdiği yerel oturum bağlantısını yeniden aç.';
probe.disabled=render.disabled=!valid;
async function send(path,body){
  const response=await fetch(path,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-Forge-Session':key},body:JSON.stringify(body)});
  if(!response.ok){const j=await response.json().catch(()=>null);throw new Error(j?.error||'Yerel işlem tamamlanamadı.');}
  return response;
}
async function perform(generate){
  if(!valid||busy)return;
  const prompt=input.value.trim();
  if(!prompt){status.textContent='Önce bir komut yaz.';return;}
  busy=probe.disabled=render.disabled=true;
  try{
    status.textContent='Local Dream’e aynı telefon üzerinden bağlanıyor…';
    const token=await (await send('/api/tokenize',{prompt})).json();
    if(!Number.isInteger(token.count)||!Number.isInteger(token.max_length))throw new Error('Model geçerli token bilgisi vermedi.');
    status.textContent='Yerel model yanıt verdi: '+token.count+' / '+token.max_length+' token.';
    if(!generate)return;
    if(token.count>token.max_length)throw new Error('Komut sınırı aşıldı. Kesilmemesi için kısalt.');
    if(!el('seed').reportValidity())return;
    const seed=el('seed').valueAsNumber;
    const [width,height]=el('size').value.split('x').map(Number);
    status.textContent='Yerel CPU çiziyor. Telefon yavaşlayabilir; sonuç gelene kadar bekle.';
    const start=performance.now(), result=await send('/api/generate',{prompt,width,height,seed});
    const fresh=await result.blob();
    if(fresh.type!=='image/png'||!fresh.size)throw new Error('Yerel motor geçerli PNG döndürmedi.');
    const decoded=await createImageBitmap(fresh);
    const dimensions=decoded.width+' × '+decoded.height+' px';
    decoded.close();
    if(currentUrl)URL.revokeObjectURL(currentUrl);
    currentImage=fresh;
    currentUrl=URL.createObjectURL(fresh);
    el('mini').src=el('picture').src=el('save').href=currentUrl;
    el('meta').textContent=dimensions+' · '+((performance.now()-start)/1000).toFixed(1)+' sn · Tohum '+result.headers.get('X-Image-Seed')+' · Yerel Android denemesi';
    output.hidden=false;
    status.textContent='Yerel çıktı geldi. Küçük ekranda görünümü ve komuta uyumu denetle.';
  }catch(e){status.textContent=e?.message||'Local Dream ile iletişim kurulamadı.';}
  finally{busy=probe.disabled=render.disabled=false;}
}
probe.addEventListener('click',()=>perform(false));
document.querySelector('form').addEventListener('submit',event=>{event.preventDefault();perform(true);});

el('save-webp').addEventListener('click',async()=>{
  if(!currentImage)return;
  const button=el('save-webp');
  button.disabled=true;
  try{
    const image=await createImageBitmap(currentImage);
    const canvas=document.createElement('canvas');
    canvas.width=image.width;canvas.height=image.height;
    try{canvas.getContext('2d',{alpha:false}).drawImage(image,0,0);}finally{image.close();}
    const encoded=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',0.92));
    if(encoded?.type!=='image/webp'||!encoded.size)throw new Error('Bu tarayıcı WebP dışa aktaramıyor; PNG indir.');
    const link=document.createElement('a'),url=URL.createObjectURL(encoded);
    link.href=url;link.download='forge-android-localdream.webp';document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }catch(e){status.textContent=e?.message||'WebP dışa aktarılamadı; PNG kullan.';}
  finally{button.disabled=false;}
});

el('sample').addEventListener('click',()=>{
  if(input.value.trim()&&!confirm('Mevcut komut örnekle değiştirilsin mi?'))return;
  input.value='Original fantasy poison alchemist for a battle card, adult man. Bronze half mask, well-lit eyes, layered olive-green leather armor. One flask of bright green poison held at chest level. Quiet dim stone apothecary behind him. Clear silhouette, detailed metal and leather, no text, no frame, vertical 2:3.';
  input.focus();
});
