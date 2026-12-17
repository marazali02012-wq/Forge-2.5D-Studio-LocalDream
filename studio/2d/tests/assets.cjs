'use strict';
// Local browser fixture: conversion/storage test, not model generation.
const { chromium }=require('playwright'), assert=require('node:assert/strict'),
  http=require('node:http'), fs=require('node:fs'), path=require('node:path');
const browserPath=process.env.FORGE_CHROMIUM || undefined;
let server=http.createServer((req,res)=>{
  if(req.url==='/assets.mjs'){res.writeHead(200,{'Content-Type':'text/javascript'});
    fs.createReadStream(path.join(__dirname,'../public/assets.mjs')).pipe(res);}
  else{res.writeHead(200,{'Content-Type':'text/html'});res.end('<!doctype html><html><body>Local fixture</body></html>');}
});
(async()=>{
  await new Promise((ok,fail)=>{server.on('error',fail);server.listen(0,'127.0.0.1',ok);});
  const browser=await chromium.launch(fs.existsSync(browserPath)?{executablePath:browserPath}:{});
  try {
    const p=await browser.newPage({acceptDownloads:true});
    const origin='http://127.0.0.1:'+server.address().port;
    const errors=[];p.on('pageerror',e=>errors.push(String(e)));
    await p.route('**/*',route=>route.request().url().startsWith(origin+'/')?route.continue():route.abort());
    await p.goto(origin+'/');
    const result=await p.evaluate(async()=>{
      const a=await import('/assets.mjs');
      const check=(cond,label)=>{if(!cond)throw new Error(label);};
      const c=document.createElement('canvas');c.width=20;c.height=20;
      const x=c.getContext('2d');x.fillStyle='#22ee28';x.fillRect(4,4,12,12);
      const getBlob=(mime)=>new Promise(ok=>c.toBlob(ok,mime,.9));
      const png=await getBlob('image/png');
      const sample=async(blob,points)=>{
        const i=await a.decodeImage(blob);
        try {
          const t=document.createElement('canvas');t.width=i.width;t.height=i.height;
          const ctx=t.getContext('2d');ctx.drawImage(i.bitmap,0,0);
          return points.map(([x,y])=>[...ctx.getImageData(x,y,1,1).data]);
        }finally{i.close();}
      };
      const webp=await a.convertImage(png,'webp');
      const roundTrip=await a.convertImage(webp,'png');
      const px=await sample(roundTrip,[[0,0],[9,9]]);
      check(webp.type==='image/webp' && roundTrip.type==='image/png' && px[0][3]===0 && px[1][3]===255,'PNG/WebP alpha/roundtrip');
      const jpeg=await getBlob('image/jpeg');
      const j=await a.decodeImage(jpeg);
      check(j.width===20 && j.height===20,'JPEG dimensions');j.close();
      const fake=png.slice(0,png.size,'image/webp');
      check(await a.decodeImage(fake).then(()=>false,()=>true),'reject MIME spoof');
      const large=await png.arrayBuffer();new DataView(large).setUint32(16,1000000);
      check(await a.decodeImage(new Blob([large],{type:'image/png'})).then(()=>false,()=>true),'predecode bound');
      x.fillStyle='#fff';x.fillRect(0,0,20,20);
      x.fillStyle='#0554dd';x.fillRect(4,4,12,12);
      x.fillStyle='#fff';x.fillRect(9,9,2,2); // enclosed, same color as external background.
      const withBackground=await getBlob('image/png');
      const cut=await a.removeBackground(withBackground,{tolerance:10});
      const bg=await sample(cut,[[0,0],[4,4],[9,9]]);
      check(bg[0][3]===0 && bg[1][3]===255 && bg[2][3]===255,'remove only edge-connected background');
      x.fillStyle='#fff';x.fillRect(0,0,20,20);
      const empty=await getBlob('image/png');
      check(await a.removeBackground(empty).then(()=>false,()=>true),'protect complete deletion');
      check((await a.listGallery()).length===0,'nothing was stored implicitly');
      window.forgeFixture={a,png};
      const initial=await a.saveToGallery(png,{filename:'../savaş.webp',prompt:'Türkçe komut'});
      check(initial.filename==='savaş.png'&&initial.prompt==='Türkçe komut'&&initial.width===20,'sanitized metadata');
      const writes=await Promise.allSettled(Array.from({length:22},()=>a.saveToGallery(png,{filename:'test'})));
      const saved=await a.listGallery();
      check(writes.filter(r=>r.status==='fulfilled').length===19 && saved.length===20,'transactional gallery limit');
      await a.deleteFromGallery(initial.id);
      check((await a.listGallery()).length===19,'delete exact entry');
      return {webpBytes:webp.size,alpha:px.map(p=>p[3]),background:bg.map(p=>p[3]),gallery:saved.length};
    });
    const dPromise=p.waitForEvent('download');
    const emitted=await p.evaluate(()=>forgeFixture.a.saveImage(forgeFixture.png,'../kılıç.svg'));
    const d=await dPromise;
    assert.equal(emitted,'kılıç.png');
    assert.equal(d.suggestedFilename(),'kılıç.png');
    await p.reload();
    assert.equal(await p.evaluate(async()=>(await (await import('/assets.mjs')).listGallery()).length),19);
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({passed:true,...result,verifiedDownload:emitted,galleryAfterReload:19}));
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>server.close());
