// Forge 2D: local-only image operations. No cross-origin data transfer.
const MAX_INPUT = 12 * 1024 * 1024;
const MAX_EDGE = 4096;
const MAX_PIXELS = 8_388_608;
const GALLERY_MAX = 20;
const GALLERY_BYTES = 25 * 1024 * 1024;
const FORMATS = new Map([['image/png','png'],['image/webp','webp'],['image/jpeg','jpg']]);
const DB = 'forge-2d-gallery-v1';
const STORE = 'images';
const fail = message => new Error(message);

function checkedSize(width, height) {
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) ||
      width < 1 || height < 1 || width > MAX_EDGE || height > MAX_EDGE || width * height > MAX_PIXELS) {
    throw fail('Görsel en fazla 4096 px kenar ve 8,4 megapiksel olabilir.');
  }
  return [width, height];
}

function imageType(blob) {
  if (!(blob instanceof Blob) || !FORMATS.has(blob.type) || blob.size === 0) {
    throw fail('Geçerli bir PNG, WebP veya JPEG gerekli.');
  }
  if (blob.size > MAX_INPUT) throw fail('Görsel 12 MB sınırını aşıyor.');
  return blob.type;
}

async function inspectSize(blob) {
  const mime = imageType(blob);
  const u = new Uint8Array(await blob.slice(0, 256 * 1024).arrayBuffer());
  const d = new DataView(u.buffer);
  const str = (i, n) => String.fromCharCode(...u.slice(i, i+n));
  const dim = (w,h) => {checkedSize(w,h); return [w,h];};
  if (mime === 'image/png' && u.length >= 24 && d.getUint32(0) === 0x89504e47 &&
      d.getUint32(4) === 0x0d0a1a0a && d.getUint32(8) === 13 && str(12,4) === 'IHDR') {
    return dim(d.getUint32(16), d.getUint32(20));
  }
  if (mime === 'image/webp' && u.length >= 30 && str(0,4) === 'RIFF' && str(8,4) === 'WEBP') {
    const mode = str(12,4);
    if (mode === 'VP8X') {
      const x = i => u[i] | u[i+1] << 8 | u[i+2] << 16;
      return dim(x(24)+1, x(27)+1);
    }
    if (mode === 'VP8 ' && u[23] === 0x9d && u[24] === 1 && u[25] === 0x2a) {
      return dim(d.getUint16(26,true)&0x3fff, d.getUint16(28,true)&0x3fff);
    }
    if (mode === 'VP8L' && u[20] === 0x2f) {
      const bits = d.getUint32(21,true);
      return dim((bits & 0x3fff)+1, ((bits>>>14)&0x3fff)+1);
    }
  }
  if (mime === 'image/jpeg' && u.length >= 4 && d.getUint16(0) === 0xffd8) {
    const sof = new Set([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf]);
    for (let i=2; i+4<=u.length;) {
      if (u[i++]!==0xff) break;
      while (u[i]===0xff) i++;
      const marker = u[i++];
      if (marker === 0xda || marker === 0xd9 || i+2>u.length) break;
      if (marker === 0x01 || (marker>=0xd0 && marker<=0xd7)) continue;
      const n=d.getUint16(i);
      if (n<2 || i+n>u.length) break;
      if (sof.has(marker) && n>=7) return dim(d.getUint16(i+5),d.getUint16(i+3));
      i+=n;
    }
  }
  throw fail('Görsel başlığı bozuk veya biçimle uyuşmuyor.');
}

export async function decodeImage(blob) {
  await inspectSize(blob);
  let bitmap;
  try {
    bitmap = await createImageBitmap(blob);
    checkedSize(bitmap.width, bitmap.height);
    return {bitmap, width:bitmap.width, height:bitmap.height, close:()=>bitmap.close()};
  } catch (e) {
    bitmap?.close();
    throw fail('Görsel tarayıcıda güvenle açılamadı.');
  }
}

function newCanvas(w,h) {
  const canvas = document.createElement('canvas');
  canvas.width=w; canvas.height=h;
  const ctx=canvas.getContext('2d',{alpha:true,willReadFrequently:true});
  if (!ctx) throw fail('Tarayıcıda görsel düzenleme açılamadı.');
  return {canvas,ctx};
}

const encode = (canvas,mime,quality) => new Promise((resolve,reject)=>{
  canvas.toBlob(blob=>blob && blob.type===mime ? resolve(blob) : reject(fail('Bu biçimde çıktı alınamadı.')),mime,quality);
});

export async function convertImage(blob,format,{quality=.92}={}) {
  const mime=format==='png' ? 'image/png' : format==='webp' ? 'image/webp' : null;
  if (!mime) throw fail('Çıkış biçimi PNG veya WebP olmalı.');
  const i=await decodeImage(blob);
  try {
    if (blob.type===mime) return blob;
    const {canvas,ctx}=newCanvas(i.width,i.height);
    ctx.drawImage(i.bitmap,0,0);
    return await encode(canvas,mime,quality);
  } finally {i.close();}
}

function suitableName(name, mime) {
  const basename=String(name || 'arena-studio-gorsel').normalize('NFKC')
    .replace(/\.[^.]{1,8}$/u,'').replace(/[^\p{L}\p{N} ._-]/gu,'-')
    .replace(/^[.\s-]+|[.\s-]+$/gu,'').slice(0,90);
  return (basename || 'arena-studio-gorsel') + '.' + FORMATS.get(mime);
}

export function saveImage(blob, filename) {
  const mime=imageType(blob);
  const url=URL.createObjectURL(blob);
  const a=document.createElement('a');
  a.href=url; a.download=suitableName(filename,mime); a.hidden=true;
  document.body.append(a);
  try { a.click(); } finally { a.remove(); setTimeout(()=>URL.revokeObjectURL(url),30_000); }
  return a.download;
}

// Not AI matting: remove only same-color pixels connected to the outside.
export async function removeBackground(blob,{tolerance=40}={}) {
  if (!Number.isFinite(tolerance)||tolerance<0||tolerance>140) throw fail('Eşik 0 ile 140 arasında olmalı.');
  const i=await decodeImage(blob);
  try {
    const {width:w,height:h}=i;
    const {canvas,ctx}=newCanvas(w,h);
    ctx.drawImage(i.bitmap,0,0);
    const image=ctx.getImageData(0,0,w,h),data=image.data;
    const corners=[0,w-1,w*(h-1),w*h-1].map(p=>[...data.subarray(p*4,p*4+4)]).filter(c=>c[3]>=192);
    if (corners.length<2) return await encode(canvas,'image/png');
    const t=tolerance*tolerance, colorDistance=(r,g,b,c)=>(r-c[0])**2+(g-c[1])**2+(b-c[2])**2;
    let palette=[];
    for (const c of corners) {
      const set=corners.filter(v=>colorDistance(v[0],v[1],v[2],c)<=t);
      if (set.length>palette.length) palette=set;
    }
    if (palette.length<2) throw fail('Köşelerde ortak arka plan rengi yok; bu yöntem bu görsele uygun değil.');
    const bg=[0,1,2].map(k=>palette.reduce((sum,c)=>sum+c[k],0)/palette.length);
    const queue=new Uint32Array(w*h), marked=new Uint8Array(w*h);
    let head=0,tail=0,removed=0,original=0;
    for(let n=3;n<data.length;n+=4) if(data[n]) original++;
    function add(p) {
      if (marked[p]) return;
      marked[p]=1;
      const n=p*4;
      if (!data[n+3] || colorDistance(data[n],data[n+1],data[n+2],bg)<=t) {
        if (data[n+3]) removed++;
        data[n+3]=0; queue[tail++]=p;
      }
    }
    for(let x=0;x<w;x++) {add(x);add(x+w*(h-1));}
    for(let y=1;y<h-1;y++) {add(y*w);add(y*w+w-1);}
    while(head<tail) {
      const p=queue[head++],x=p%w;
      if(x>0)add(p-1);if(x<w-1)add(p+1);
      if(p>=w)add(p-w);if(p+w<w*h)add(p+w);
    }
    if (original && removed>=original*.98) throw fail('Arka plan renkle ayrılamadı; silme yapılmadı.');
    ctx.putImageData(image,0,0);
    return await encode(canvas,'image/png');
  } finally {i.close();}
}

function openGallery() {
  return new Promise((resolve,reject)=>{
    if (!globalThis.indexedDB) {reject(fail('Tarayıcı galeriyi desteklemiyor; bunun yerine indir.'));return;}
    const request=indexedDB.open(DB,1);
    request.onupgradeneeded=()=>request.result.createObjectStore(STORE,{keyPath:'id'});
    request.onerror=()=>reject(fail('Yerel galeri açılamadı; dosyayı indirebilirsin.'));
    request.onblocked=()=>reject(fail('Galeriyi başka sekme kullanıyor.'));
    request.onsuccess=()=>resolve(request.result);
  });
}

async function galleryTxn(mode, run) {
  const db=await openGallery();
  return new Promise((resolve,reject)=>{
    let tx, value, error;
    const failure=()=>reject(error ?? fail('Yerel galeri yazılamadı; yer aç veya dosyayı indir.'));
    try {
      tx=db.transaction(STORE,mode);
      tx.oncomplete=()=>{db.close();resolve(value);};
      tx.onabort=()=>{db.close();failure();};
      run(tx.objectStore(STORE),x=>{value=x;},err=>{error=err;tx.abort();});
    } catch(e) {
      db.close();reject(e);
    }
  });
}

export async function saveToGallery(blob,options={}) {
  const mime=imageType(blob);
  const image=await decodeImage(blob);
  const {width,height}=image;
  image.close();
  const record={id:crypto.randomUUID(),createdAt:Date.now(),width,height,blob,
    filename:suitableName(options.filename,mime),
    prompt:String(options.prompt??'').slice(0,2000), provider:String(options.provider??'').slice(0,100),
    model:String(options.model??'').slice(0,100)};
  return await galleryTxn('readwrite',(store,done,abort)=>{
    const request=store.getAll();
    request.onsuccess=()=>{
      const rows=request.result;
      if (rows.length>=GALLERY_MAX || rows.reduce((n,x)=>n+x.blob.size,0)+blob.size>GALLERY_BYTES) {
        abort(fail('Galeri dolu: 20 görsel veya 25 MB sınırı. Önce bir görseli sil veya indir.'));
        return;
      }
      store.add(record);
      done(record);
    };
  });
}

export async function listGallery() {
  return await galleryTxn('readonly',(store,done)=>{
    const request=store.getAll();
    request.onsuccess=()=>done(request.result.sort((a,b)=>b.createdAt-a.createdAt));
  });
}

export async function deleteFromGallery(id) {
  if (typeof id!=='string'||id.length>100) throw fail('Geçersiz galeri kaydı.');
  await galleryTxn('readwrite',store=>store.delete(id));
}
