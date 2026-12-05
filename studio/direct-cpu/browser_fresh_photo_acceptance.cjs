/* Run only in the local, TLS-verified fixture harness. No hosted requests. */
const { chromium }=require('playwright');
const { validateBytes }=require('gltf-validator');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const [folder,exe,jpg,png]=process.argv.slice(2);
const session=JSON.parse(fs.readFileSync(join(folder,'session.json')));
const {origin,port,tokens,baseline}=session;
assert.equal(origin,'https://forge-r70-editor-preview.onrender.com');
const spki=fs.readFileSync(join(folder,'spki'),'ascii').trim();
const digest=b=>createHash('sha256').update(b).digest('hex');
const record=[];
(async()=>{
 const b=await chromium.launch({executablePath:exe,args:['--no-sandbox','--no-proxy-server',
  '--host-resolver-rules=MAP forge-r70-editor-preview.onrender.com 127.0.0.1:'+port+', MAP * ~NOTFOUND',
  '--ignore-certificate-errors-spki-list='+spki,'--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
 for(const [i,file,width,tamper] of [[0,jpg,393,false],[1,png,320,false],[2,png,393,true]]){
  const p=await b.newPage({acceptDownloads:true,isMobile:true,viewport:{width,height:852},extraHTTPHeaders:
   {'X-Local-Test-Run':tamper?'tamper':String(i)}});
  const errors=[],statuses=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('response',async r=>{if(r.url()===origin+'/forge-ai/generate')statuses.push(r.status())});
  if(i===0)assert.equal(digest(await (await p.goto(origin+'/')).body()),baseline);
  await p.goto(origin+'/3d-test/#forge-pilot='+tokens[i]);
  const status=p.locator('#f3-state');
  await p.waitForFunction(()=>document.querySelector('#f3-state').textContent==='Dosya seçerek başla.');
  assert(await p.locator('#f3-settings').isHidden());
  assert.equal(await p.locator('header > b').textContent(),'FORGE STUDIO F01');
  assert.equal(await p.locator('#parts > button').count(),0,'The Studio pilot must not start with a stock model');
  assert(await p.locator('#f3-result').isHidden(),'No download before a new response');
  assert(!p.url().includes('#'),'Invite removed from address after claim');
  assert(await p.locator('#f3-panel').evaluate(x=>x.scrollWidth<=x.clientWidth+1));
  await p.locator('#f3-image').setInputFiles(file);
  await p.locator('#f3-preview').waitFor({state:'visible',timeout:3500}).catch(async e=>{throw Error((await status.textContent())+' '+e.message)});
  assert(await p.locator('#f3-result').isHidden(),'Selection must not expose a prefab');
  const started=performance.now();
  await p.locator('#f3-run').click();
  if(tamper){
   await p.waitForFunction(()=>document.querySelector('#f3-state').textContent==='İndirilen GLB sunucu çıktısıyla eşleşmedi.',null,{timeout:275000});
   assert(await p.locator('#f3-result').isHidden());
   assert.equal(await p.locator('#f3-download').getAttribute('href'),null);
   record.push({intentionally_bad_digest:true,rejected:true,http:statuses});
  }else{
   await p.waitForFunction(()=>{const e=document.querySelector('#f3-state');return e.dataset.kind==='error'||e.textContent.startsWith('GLB hazır')},null,{timeout:275000});
   assert((await status.textContent()).startsWith('GLB hazır'),await status.textContent());
   const downloadPromise=p.waitForEvent('download');
   await p.locator('#f3-download').click();
   const dl=join(folder,'result-'+i+'.glb');
   await (await downloadPromise).saveAs(dl);
   const seconds=(performance.now()-started)/1000;
   assert(seconds<300);assert.deepEqual(statuses,[200]);
   const data=fs.readFileSync(dl), validation=await validateBytes(new Uint8Array(data));
   assert.equal(validation.issues.numErrors,0);assert.equal(validation.issues.numWarnings,0);
   assert(validation.info.totalTriangleCount>=1000);
   await p.screenshot({path:join(folder,'photo-'+i+'.jpg'),quality:80});
   p.once('dialog',x=>x.accept());
   await p.locator('#f3-open').click();
   await p.locator('#f3-panel').waitFor({state:'hidden'});
   await p.screenshot({path:join(folder,'editor-'+i+'.jpg'),quality:80});
   record.push({input_sha256:digest(fs.readFileSync(file)), original_bytes:fs.statSync(file).size,glb_sha256:digest(data),bytes:data.length,
      triangles:validation.info.totalTriangleCount,width,seconds:Number(seconds.toFixed(3)),http:statuses,
      errors:validation.issues.numErrors,warnings:validation.issues.numWarnings,opened_in_editor:true});
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(join(folder,'browser-result.json'),JSON.stringify(record,null,2)+'\n');
  await p.close();
 }
 assert.notEqual(record[0].glb_sha256,record[1].glb_sha256);
 assert.notEqual(record[0].triangles,record[1].triangles);
 const uploaded=fs.readFileSync(join(folder,'inputs.jsonl'),'utf8').trim().split('\n').map(x=>JSON.parse(x));
 assert(record[0].original_bytes>5*1024*1024);
 assert(uploaded[0].bytes>0&&uploaded[0].bytes<=5*1024*1024);
 assert.notEqual(record[0].input_sha256,uploaded[0].sha256);
 assert.equal(record[1].input_sha256,uploaded[1].sha256);
 for(let i=0;i<2;i++) record[i].upload={bytes:uploaded[i].bytes,sha256:uploaded[i].sha256};
 assert.deepEqual(uploaded.map(x=>x.job),['0','1','tamper']);
 fs.writeFileSync(join(folder,'browser-result.json'),JSON.stringify(record,null,2)+'\n');
 console.log(JSON.stringify(record));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
