// Run from repo root with a verified local CPU runtime and synthetic PNG.
const {chromium}=require('playwright');
const fs=require('node:fs'), assert=require('node:assert/strict'), cp=require('node:child_process'), crypto=require('node:crypto');
const token=crypto.randomBytes(32).toString('hex');
const server=(args,env={})=>cp.spawn('python3',args,{env:{...process.env,...env},stdio:'inherit'});
const ui=server(['-m','http.server','18761','--bind','127.0.0.1','--directory','/tmp/forge-uiqa']);
const engine=server(['studio/direct-cpu/serve_static.py','--runtime',process.env.FORGE_QA_RUNTIME,'--port','18762','--editor-origin','http://127.0.0.1:18761'],{FORGE_DIRECT_TOKEN:token});
const input=process.env.FORGE_QA_PNG;
const origin='http://127.0.0.1:18761', api='http://127.0.0.1:18762';
async function panel(p,url=origin){await p.goto(url);await p.locator('#quickAi').click();await p.locator('[data-forge-action="forgeAiGenerate"]').click();}
async function fill(p,t=token){await p.locator('#f3-image').setInputFiles(input);await p.locator('#f3-server').fill(api);await p.locator('#f3-key').fill(t);}
async function state(p,re){await p.waitForFunction(s=>document.querySelector('#f3-state').textContent.includes(s),re);}
(async()=>{
 await new Promise(r=>setTimeout(r,1000));
 const browser=await chromium.launch({executablePath:process.env.FORGE_QA_CHROMIUM || undefined,args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const checks={};try{
 const p=await browser.newPage({viewport:{width:393,height:852},isMobile:true,hasTouch:true});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto(origin+'/before.html');await p.locator('#quickAi').click();await p.screenshot({path:'/tmp/forge-uiqa/before.jpg',quality:81});
 await panel(p);await p.locator('#f3-image').setInputFiles({name:'bad.txt',mimeType:'text/plain',buffer:Buffer.from('no')});await state(p,'5 MB');checks.invalid_type=true;
 await p.locator('#f3-image').setInputFiles({name:'big.png',mimeType:'image/png',buffer:Buffer.alloc(5*1024*1024+1)});await state(p,'5 MB');checks.oversize=true;
 await fill(p,'not-the-key');await p.locator('#f3-run').click(); await state(p,'anahtarı kabul edilmedi');checks.auth_rejection=true;
 await p.screenshot({path:'/tmp/forge-uiqa/error.jpg',quality:81});
 await p.locator('#f3-key').fill(token);const start=performance.now();
 await p.locator('#f3-run').click();await state(p,'GLB hazır');
 await p.screenshot({path:'/tmp/forge-uiqa/ready.jpg',quality:81});
 const dPromise=p.waitForEvent('download');await p.locator('#f3-download').click();const d=await dPromise;await d.saveAs('/tmp/forge-uiqa/download.glb');
 checks.real_cpu_download_sec=+( (performance.now()-start)/1000 ).toFixed(3);
 const glb=fs.readFileSync('/tmp/forge-uiqa/download.glb');
 checks.bytes=glb.length;checks.sha256=crypto.createHash('sha256').update(glb).digest('hex');
 assert.equal(glb.toString('ascii',0,4),'glTF');
 let asked=false;p.once('dialog',async d=>{asked=true;await d.dismiss()});await p.locator('#f3-open').click();assert(asked);assert(await p.locator('#f3-panel').isVisible());checks.open_cancel_keeps_scene=true;
 p.once('dialog',d=>d.accept());await p.locator('#f3-open').click();await p.locator('#f3-panel').waitFor({state:'hidden'});checks.explicit_import=true;
 await p.locator('#quickAi').click();const picker=p.waitForEvent('filechooser');await p.locator('[data-forge-action="forgeRigGenerate"]').click();assert(await picker);checks.rig_old_picker=true;
 assert.deepEqual(errors,[]);checks.page_errors=errors;
 for(const [w,h] of [[320,640],[360,800],[393,852],[1280,800]]){
 const q=await browser.newPage({viewport:{width:w,height:h}});await panel(q);
 const m=await q.locator('#f3-panel').evaluate(d=>({width:d.clientWidth,scroll:d.scrollWidth,edge:d.getBoundingClientRect().right,viewport:innerWidth}));
 assert(m.scroll<=m.width+1&&m.edge<=m.viewport);checks['layout_'+w]=m; await q.close();
 }
 // Transport-only simulated delay: no fake GLB or successful inference here.
 const q=await browser.newPage();let release;const blocked=new Promise(r=>release=r);
 let posted=0;await q.route(api+'/v1/generate',async r=>{if(r.request().method()==='POST'){posted++;await blocked;}await r.abort().catch(()=>{})});
 await panel(q);await fill(q);await q.locator('#f3-run').click();await q.waitForRequest(r=>r.method()==='POST',{timeout:3000}).catch(()=>{});await q.locator('#f3-stop').click();await state(q,'Bekleme durduruldu');assert.equal(posted,1);assert(await q.locator('#f3-run').isEnabled());release();checks.single_request_stop=true;
 const t=await browser.newPage();await t.addInitScript(()=>{const s=window.setTimeout;window.setTimeout=(fn,n,...a)=>s(fn,n===270000?500:n,...a)});
 let finish;const hold=new Promise(r=>finish=r);await t.route(api+'/v1/generate',async r=>{await hold;await r.abort().catch(()=>{})});
 await panel(t);await fill(t);await t.locator('#f3-run').click();await state(t,'4 dakika 30 saniyede');assert(await t.locator('#f3-run').isEnabled());finish();checks.deadline_accelerated_clock=true;
 fs.writeFileSync('/tmp/forge-uiqa/results.json', JSON.stringify(checks,null,2)+'\n');console.log(checks);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{ui.kill();engine.kill()});
