const fs=require('node:fs');
const assert=require('node:assert/strict');
const {createServer}=require('node:http');
const {chromium}=require('playwright');
const [htmlPath,imagePath]=process.argv.slice(2);
const html=fs.readFileSync(htmlPath);
assert.match(html.toString(),/rigRequested\?430000:270000/);
let posts=0, interrupted=0;
const worker=createServer((req,res)=>{
  res.setHeader('Access-Control-Allow-Origin','*');
  res.setHeader('Access-Control-Allow-Headers','Authorization, Content-Type');
  res.setHeader('Access-Control-Allow-Methods','POST');
  if(req.method==='OPTIONS'){res.writeHead(204).end();return;}
  assert.equal(req.method,'POST');assert.equal(req.url,'/v1/generate');
  posts++;
  req.resume();
  res.once('close',()=>{if(!res.writableEnded) interrupted++;});
});
const ui=createServer((req,res)=>res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html));
const listen=s=>new Promise(ok=>s.listen(0,'127.0.0.1',ok));
(async()=>{
 await Promise.all([listen(ui),listen(worker)]);
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_HEADLESS,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  const page=await browser.newPage();
  page.on('dialog',async d=>{
   if(d.message().startsWith('Forge AI sunucu adresi'))await d.accept('http://127.0.0.1:'+worker.address().port);
   else if(d.message().startsWith('Sunucu erişim anahtarı'))await d.accept('synthetic-test-key');
   else if(d.message().startsWith('Resmi '))await d.accept();
   else await d.dismiss();
  });
  await page.clock.install();
  await page.goto('http://127.0.0.1:'+ui.address().port);
  const old=await page.evaluate(()=>JSON.stringify(parts));
  const first=page.waitForRequest(r=>r.method()==='POST'&&r.url().includes('/v1/generate'));
  await page.locator('#forgeAiImage').setInputFiles(imagePath);
  await first;
  assert.equal(await page.locator('#forgeAiGenerate').isDisabled(),true);
  await page.clock.fastForward(265000);
  assert.equal(await page.locator('#forgeAiGenerate').isDisabled(),true);
  await page.clock.fastForward(6000);
  const expected='Statik üretim 4 dk 30 sn içinde sonuç vermedi. Dosya gelmedi; mevcut model korundu.';
  await page.waitForFunction(m=>msg.textContent===m,expected,{timeout:7000}).catch(async e=>{console.error(await page.evaluate(()=>({status:msg.textContent,now:Date.now(),busy:forgeAiBusy})));throw e;});
  assert.equal(await page.locator('#forgeAiGenerate').isEnabled(),true);
  assert.equal(await page.locator('#forgeAiImage').inputValue(),'');
  assert.equal(await page.evaluate(()=>JSON.stringify(parts)),old);
  assert.equal(posts,1);
  const stopBy=Date.now()+3000;while(!interrupted&&Date.now()<stopBy)await new Promise(r=>setTimeout(r,15));
  assert.equal(interrupted,1);
  if(process.env.FORGE_DEADLINE_SCREEN)await page.screenshot({path:process.env.FORGE_DEADLINE_SCREEN});
  console.log(JSON.stringify({clock_simulated:true,static_limit_ms:270000,rig_limit_unchanged_ms:430000,posts,client_abort_observed:interrupted,model_preserved:true,button_reenabled:true}));
 }finally{await browser.close();ui.close();worker.close();}
})().catch(e=>{console.error(e);process.exit(1)});
