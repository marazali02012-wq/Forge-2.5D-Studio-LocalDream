// UI-only fixture test: does not claim server or model generation.
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),http=require('node:http'),path=require('node:path');
const {chromium}=require('playwright');
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64');
const capabilities={providers:[
  {id:'pollinations',label:'Pollinations · Klasik',available:true,reason:'Test için maket',models:[{id:'sana',label:'Sana'}],reference:false,seed:false,minSide:128,maxSide:768,step:64,waitSeconds:0},
  {id:'comfy',label:'ComfyUI',available:true,reason:'Test için maket',models:[{id:'sdxl',label:'SDXL'}],reference:true,seed:true,minSide:256,maxSide:1536,step:64,waitSeconds:0},
]};
(async()=>{
  const seen=[];
  let mode='success';
  let caps=capabilities;
  const root=path.resolve(__dirname,'../public');
  const server=http.createServer(async (req,res)=>{
    const u=new URL(req.url,'http://localhost').pathname;
    if(u==='/api/capabilities') {res.setHeader('Content-Type','application/json');return res.end(JSON.stringify(caps));}
    if(u==='/api/generate'){
      let body='';for await(const piece of req) body+=piece;
      seen.push(JSON.parse(body));
      const nowMode=mode;
      if(nowMode==='delay') await wait(350);
      if(nowMode==='quota-hard-all'||(nowMode==='quota-hard'&&seen.at(-1).provider==='pollinations')||
        nowMode==='quota-ambiguous'||nowMode==='quota-auth'||(nowMode==='local-rate'&&seen.at(-1).provider==='pollinations')){
        res.statusCode=nowMode==='quota-auth'?401:429;
        res.setHeader('Content-Type','application/json');
        return res.end(JSON.stringify({error:'Test kotası',remaining:0,fallbackAllowed:true,
          code:nowMode==='quota-ambiguous'?'ORDINARY_RATE_LIMIT':nowMode==='local-rate'?'LOCAL_RATE_LIMIT':'QUOTA_EXHAUSTED_PRE_ACCEPTANCE'}));
      }
      if(nowMode==='quota'){res.statusCode=429;res.setHeader('Content-Type','application/json');return res.end(JSON.stringify({error:'Test kotası'}));}
      res.setHeader('Content-Type','image/png');res.setHeader('X-Forge-Model',seen.at(-1).model);return res.end(png);
    }
    const names={'/':'index.html','/style.css':'style.css','/app.mjs':'app.mjs','/assets.mjs':'assets.mjs'};
    if(!names[u]){res.statusCode=404;return res.end();}
    res.setHeader('Content-Type',({'.css':'text/css','.mjs':'text/javascript','.html':'text/html'})[path.extname(names[u])]);
    return res.end(await fs.readFile(path.join(root,names[u])));
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const base='http://127.0.0.1:'+server.address().port+'/';
  const browser=await chromium.launch({executablePath:process.env.FORGE_CHROMIUM || undefined});
  try{
    const page=await browser.newPage({viewport:{width:360,height:800},isMobile:true,hasTouch:true,acceptDownloads:true});
    page.setDefaultTimeout(8000);const errors=[];page.on('pageerror',e=>errors.push(String(e)));
    await page.goto(base);await page.waitForFunction(()=>!document.querySelector('#generate').disabled);
    assert.equal(await page.locator('#category option').count(),9);
    assert.equal(await page.locator('#seed-area').isHidden(),true);
    assert.equal(await page.locator('#reference-area').isHidden(),true);
    assert.match(await page.locator('#provider-information').innerText(),/filigran/i);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),360);
    await page.locator('#prompt').fill('Türkçe savaş alanı: sisli taş köprü');
    await page.locator('#generate').tap(); await page.locator('#gallery .result').waitFor();
    assert.equal(seen.length,1);console.error('preview ok');
    assert.match(seen[0].prompt,/^Türkçe savaş alanı:/);
    assert.equal('seed' in seen[0],false);assert.equal('reference' in seen[0],false);
    assert.equal(await page.getByRole('button',{name:'Düz fonu kaldır',exact:true}).count(),0);
    assert.match(await page.locator('.result > p').textContent(),/1 × 1 px/);
    const downloadPromise=page.waitForEvent('download',{timeout:5000}).then(d=>d,e=>e);
    await page.getByRole('button',{name:'WebP indir',exact:true}).tap();
    const download=await downloadPromise;
    assert.ok(!('stack' in download), 'download did not start: '+await page.locator('#status').innerText());
    console.error('download ok');assert.match(download.suggestedFilename(),/\.webp$/);
    await page.getByRole('button',{name:'Bu cihaza kaydet',exact:true}).tap();
    await page.getByText('Görsel bu tarayıcının yerel galerisine kaydedildi.').waitFor();
    console.error('saved ok');await page.reload();
    await page.locator('#gallery .result').waitFor();
    await page.getByRole('button',{name:'Bu cihazdan sil',exact:true}).tap();
    await page.locator('#empty-gallery').waitFor();
    console.error('reload/delete ok');mode='quota';
    await page.locator('#prompt').fill('İkinci bir sahne');
    await page.locator('#generate').tap();
    await page.getByRole('button',{name:'Alternatif motor seç'}).waitFor();
    assert.equal(seen.length,2);
    await page.locator('#fallback').tap();
    assert.equal(await page.locator('#provider').inputValue(),'comfy');
    assert.equal(seen.length,2,'auto-fallback unexpectedly submitted');
    assert.equal(await page.locator('#reference-area').isVisible(),true);
    assert.equal(await page.locator('#seed-area').isVisible(),true);
    await page.locator('#seed').fill('222');
    await page.locator('#reference').setInputFiles({name:'only-ui-fixture.png',mimeType:'image/png',buffer:png});
    await page.locator('#count').selectOption('2');mode='success';
    await page.locator('#generate').tap();
    await page.getByText('2 görsel üretildi.',{exact:false}).waitFor();
    assert.equal(seen.length,4);console.error('batch ok');
    assert.deepEqual(seen.slice(2).map(x=>x.seed),[222,223]);
    assert.ok(seen.slice(2).every(x=>x.reference.startsWith('data:image/png;base64,')));
    mode='delay';
    await page.locator('#generate').tap();
    await page.locator('#cancel').tap();
    await page.getByText('Durduruldu.',{exact:false}).waitFor();
    await wait(400);
    assert.ok(seen.length<=5,'cancel must stop subsequent batch requests');
    assert.deepEqual(errors,[]);
    await page.screenshot({path:path.resolve(__dirname,'mobile-360.png'),fullPage:true});
    caps={providers:[
      capabilities.providers[0],
      {...capabilities.providers[1],verifiedFree:true,models:[{...capabilities.providers[1].models[0],verifiedFree:true}]},
    ]};
    await page.reload();
    await page.locator('#fallback-consent').waitFor();
    assert.equal(await page.locator('#fallback-consent').isChecked(),false);
    assert.match(await page.locator('#provider-information').innerText(),/bilinmiyor/);
    assert.match(await page.locator('#fallback-disclosure').innerText(),/ComfyUI/);
    await page.locator('#prompt').fill('Test senaryosu');
    const step=async(testMode,want)=>{
      const n=seen.length;
      mode=testMode;
      await page.locator('#generate').click();
      await page.waitForFunction(()=>!document.querySelector('#generate').disabled);
      assert.deepEqual(seen.slice(n).map(r=>r.provider),want);
    };
    await step('quota-hard',['pollinations']); // unchecked default
    await page.locator('#fallback-consent').check();
    await step('quota-ambiguous',['pollinations']);
    await step('quota-auth',['pollinations']);
    await page.locator('#count').selectOption('2');
    await step('quota-hard',['pollinations','comfy','pollinations']); // never submit a second alternate in the same run
    await page.locator('#count').selectOption('1');
    await step('local-rate',['pollinations','comfy']);
    await step('quota-hard-all',['pollinations','comfy']); // no bounce even if alternate rejects
    await step('quota-hard',['pollinations','comfy']);
    await page.getByText('alternatif: ComfyUI',{exact:false}).waitFor();
    assert.match(await page.locator('#provider-information').innerText(),/kalan kota: 0/i);
    await page.locator('#width').fill('128');
    assert.equal(await page.locator('#fallback-consent-area').isHidden(),true);
    await step('quota-hard',['pollinations']);
    await page.locator('#width').fill('512');
    assert.equal(await page.locator('#fallback-consent').isChecked(),false);
    assert.deepEqual(errors,[]);
    const off=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
    await off.goto(base);await off.waitForFunction(()=>!document.querySelector('#generate').disabled);
    await off.locator('#language-options summary').click();
    assert.equal(await off.locator('#prompt-example option').count(),6);
    await off.locator('#prompt-example').selectOption('savas-alani');
    await off.locator('#insert-example').click();
    const original=await off.locator('#prompt').inputValue();
    assert.match(original,/Fantastik savaş alanı:/);
    assert.match(await off.locator('#prompt-en').inputValue(),/Fantasy battlefield/);
    assert.equal(await off.locator('#render-en').isChecked(),false);
    assert.equal(await off.locator('#insert-example').isDisabled(),true);
    await off.locator('#prompt-en').fill('An edited English prompt for this render.');
    mode='success';
    await off.locator('#render-en').check();
    await off.locator('#generate').click();await off.locator('#gallery .result').waitFor();
    const card=off.locator('#gallery .result').first();
    const output=card.locator('img').first();
    const src=await output.getAttribute('src');
    await card.getByRole('button',{name:'Kart boyutunda incele'}).click();
    const inset=card.locator('.card-fit img');
    assert.equal(await inset.getAttribute('src'),src);
    assert.deepEqual(await inset.evaluate(img=>[img.clientWidth,img.clientHeight,getComputedStyle(img).objectFit]),[96,144,'contain']);
    const cardDownload=off.waitForEvent('download');
    await card.getByRole('button',{name:'PNG indir',exact:true}).click();
    assert.deepEqual(await fs.readFile(await (await cardDownload).path()),png);
    await card.getByRole('button',{name:'Kart boyutunda incele'}).click();
    assert.equal(await card.locator('.card-fit').isHidden(),true);
    assert.equal(seen.at(-1).prompt,'An edited English prompt for this render.');
    assert.equal(await off.locator('#prompt').inputValue(),original);
    await off.locator('#render-en').uncheck();
    await off.locator('#generate').click();
    await off.waitForFunction(()=>!document.querySelector('#generate').disabled);
    assert.ok(seen.at(-1).prompt.startsWith(original));
    assert.ok(!seen.at(-1).prompt.includes('An edited English prompt'));
    assert.equal(await off.evaluate(()=>document.documentElement.scrollWidth),390);
    caps={providers:[capabilities.providers[0],{
      ...capabilities.providers[1],id:'cpu',label:'Yerel CPU (kendi sunucun)',verifiedFree:true,
      models:[{id:'tiny-sd-cpu',label:'Tiny-SD (CPU)',verifiedFree:true}],
      reference:false,maxSide:512
    }]};
    await off.reload();
    await off.locator('#width').fill('512');
    await off.locator('#height').fill('512');
    assert.match(await off.locator('#fallback-disclosure').innerText(),/Yerel CPU taslak \(deneysel\).*Komuta uyum garanti değil/);
    await off.locator('#provider').selectOption('cpu');
    assert.match(await off.locator('#provider option:checked').textContent(),/^Yerel CPU taslak \(deneysel\)$/);
    assert.match(await off.locator('#provider-information').innerText(),/Komuta uyum garanti değil; oyun görseli için denetle\./);
    caps={providers:[{id:'disabled',label:'Motor',available:false,reason:'Kota yok'}]};
    await off.goto(base);await off.getByText('Kota yok',{exact:true}).waitFor();
    assert.equal(await off.locator('#generate').isDisabled(),true);
    assert.equal(await off.evaluate(()=>document.documentElement.scrollWidth),390);
    console.log(JSON.stringify({scope:'chromium UI then fixture backend only; no actual AI',widths:[360,390],categories:9,verified:['card fit 96×144 without crop or PNG byte changes','experimental CPU label and caution in selection and fallback','390px explicit English request preserves Turkish source','PNG response previews / WebP download','browser storage save/reload/delete','provider capabilities / watermark & seed','429 manual and opt-in pre-acceptance one-time fallback, unknown and advertised quotas','sequential batch seeds and optional reference','cancel no next request','closed provider disables submit'],jsErrors:errors}));
  }finally {await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exit(1);});
