"use strict";
const fs = require("node:fs"), path = require("node:path");
const { randomBytes, createHash } = require("node:crypto");
const { spawn } = require("node:child_process"), { once } = require("node:events");
const assert = require("node:assert/strict");
const { Miniflare } = require("miniflare");
const { chromium } = require("playwright");
const { validateBytes } = require("gltf-validator");
const continuous=process.argv.includes("--continuous");
const [runtime, image, chrome, out] = process.argv.slice(2).map(p => path.resolve(p));
const app = randomBytes(32).toString("hex"), worker = randomBytes(32).toString("hex");
const mf = new Miniflare({ modules:true, scriptPath:path.join(__dirname,"queue.mjs"),
  compatibilityDate:"2026-01-01", durableObjects:{QUEUE:{className:"ForgePrivateQueue",useSQLite:true}},
  bindings:{EDITOR_TOKEN:app,WORKER_TOKEN:worker,FORGE_BOUNDED_WAIT:"1"}, host:"127.0.0.1", port:0 });
const sha = b => createHash("sha256").update(b).digest("hex");
let browser, child, productionTimer;
async function main() {
  assert.ok(!fs.existsSync(out));
  fs.mkdirSync(out);
  const host = (await mf.ready).origin;
  assert.equal(new URL(host).hostname,"127.0.0.1");
  const auth = token => ({authorization:"Bearer "+token});
  const call = (p, init={}) => fetch(host+p, {...init,redirect:"error"});
  for (const [url, token] of [["/api/jobs",null],["/api/jobs",worker],["/worker/claim",app]]) {
    assert.equal((await call(url,{method:"POST",headers:token?auth(token):{}})).status,401);
  }
  assert.equal((await mf.dispatchFetch(host+"/api/jobs",{method:"POST",headers:auth(app),body:Buffer.alloc(1500001)})).status,413);
  assert.equal((await call("/api/jobs",{method:"POST",headers:auth(app),body:"bad image"})).status,415);
  console.log("AUTH_AND_INPUT_GUARDS_OK");
  browser=await chromium.launch({executablePath:chrome,args:["--no-sandbox"]});
  const page=await browser.newPage({viewport:{width:390,height:740},hasTouch:true,isMobile:true,acceptDownloads:true});
  const uiErrors=[], outside=[];
  page.on("pageerror",e=>uiErrors.push(e.message));
  page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(host+"/"))outside.push(r.url());});
  await page.goto(host);
  await page.getByLabel("Özel test anahtarı").fill(app);
  await page.getByLabel("Fotoğraf").setInputFiles(image);
  const rejected=page.waitForResponse(r=>r.url()===host+"/api/jobs"&&r.request().method()==="POST");
  let mark=Date.now();
  await page.getByRole("button",{name:"Üret",exact:true}).tap();
  assert.equal((await rejected).status(),503);
  await page.getByText("Üretim motoru çevrimdışı.",{exact:false}).waitFor();
  const offlineRejectSeconds=(Date.now()-mark)/1000;
  await page.getByLabel("Özel test anahtarı").fill("");
  await page.screenshot({path:path.join(out,"00-motor-kapali.png"),fullPage:true});
  await page.getByLabel("Özel test anahtarı").fill(app);
  assert.equal((await call("/worker/claim",{method:"POST",headers:{...auth(worker),"x-forge-capability":"delivery-v2"}})).status,204);
  mark=Date.now();
  const submitted=page.waitForResponse(r=>r.url()===host+"/api/jobs"&&r.request().method()==="POST");
  submitted.catch(()=>{});
  await page.getByRole("button",{name:"Üret",exact:true}).click();
  const answer=await submitted;
  assert.equal(answer.status(),202);
  await page.getByText("Sırada. Dot açıldığında işi alacak.",{exact:false}).waitFor();
  // Reuse the same job by image hash instead of relying on the CDP body cache.
  const queued=await (await call("/api/jobs",
    {method:"POST",headers:auth(app),body:fs.readFileSync(image)})).json();
  assert.equal(queued.status,"queued");
  const id=queued.id;
  console.log("EDITOR_JOB_QUEUED");
  assert.equal((await call("/api/jobs",{method:"POST",headers:auth(app),
    body:Buffer.concat([fs.readFileSync(image),Buffer.of(0)])})).status,429);
  assert.equal((await call("/api/jobs/"+id+"/model",{headers:auth(app)})).status,409);
  assert.equal((await call("/worker/jobs/"+id+"/input",{headers:auth(worker)})).status,409);
  const dup=await Promise.all(Array.from({length:3},()=>call("/api/jobs",
    {method:"POST",headers:auth(app),body:fs.readFileSync(image)}).then(r=>r.json())));
  assert.ok(dup.every(x=>x.id===id));
  await page.getByLabel("Özel test anahtarı").fill("");
  await page.screenshot({path:path.join(out,"01-kuyrukta.png"),fullPage:true});
  await page.reload();
  assert.equal(await page.locator("#token").inputValue(),"");
  await page.getByRole("button",{name:"Son işi takip et",exact:true}).waitFor();
  await page.getByLabel("Özel test anahtarı").fill(app);
  await page.getByRole("button",{name:"Son işi takip et",exact:true}).click();
  await page.getByText("Sırada. Dot açıldığında işi alacak.",{exact:false}).waitFor();
  await page.getByLabel("Özel test anahtarı").fill("");
  const start=Date.now();
  child=spawn("python3",[path.join(__dirname,"dot_worker.py"),"--url",host,"--runtime",runtime,...(continuous?["--continuous"]:[])],
    {env:{...process.env,FORGE_BRIDGE_WORKER_TOKEN:worker}});
  let stdout="",stderr="";
  let reported;
  const line=new Promise(resolve=>reported=resolve);
  const timeout= new Promise((_,reject)=>{productionTimer=setTimeout(()=>reject(Error("Worker produced no fresh response")),280000);});
  timeout.catch(()=>{});
  child.stdout.on("data",x=>{if(String(x).includes("\n"))reported();});
  child.stdout.on("data",x=>stdout+=String(x));
  child.stderr.on("data",x=>stderr+=String(x));
  const exited=once(child,"exit");
  await page.getByText("Dot modeli üretiyor.",{exact:false}).waitFor({timeout:15000});
  const another=await call("/worker/claim",{method:"POST",headers:{...auth(worker),"x-forge-capability":"delivery-v2"}});
  assert.equal(another.status,204,"second worker must not receive an active job");
  await page.screenshot({path:path.join(out,"02-dot-uretiyor.png"),fullPage:true});
  console.log("DOT_CLAIMED_ONCE");
  if(continuous){
    await Promise.race([line,timeout,exited.then(([code])=>{throw Error("Continuous worker exited: "+code+" "+stderr);})]);
    assert.equal(child.exitCode,null);
  } else {
    const [code]=await exited;
    assert.equal(code,0,stderr);
  }
  clearTimeout(productionTimer);
  const w=JSON.parse(stdout);
  assert.equal(w.status,"done");
  let state=await (await call("/api/jobs/"+id,{headers:auth(app)})).json();
  assert.equal(state.device,"cpu");
  assert.equal(state.sha256,w.sha256);
  await page.getByRole("button",{name:"GLB indir",exact:true}).waitFor({timeout:16000});
  const waiting=page.waitForEvent("download");
  waiting.catch(()=>{});
  await page.getByRole("button",{name:"GLB indir",exact:true}).click();
  const d=await waiting, file=path.join(out,"forge.glb");
  await d.saveAs(file);
  await page.getByText("GLB indirildi. Aygıt: cpu.").waitFor();
  await page.screenshot({path:path.join(out,"03-glb-indi.png"),fullPage:true});
  const endToEndSeconds=(Date.now()-mark)/1000;
  const data=fs.readFileSync(file);
  assert.equal(sha(data),state.sha256);
  assert.equal(data.length,state.bytes);
  const v=await validateBytes(new Uint8Array(data));
  assert.equal(v.issues.numErrors,0);
  assert.equal(v.issues.numWarnings,0);
  page.once("dialog", d => d.dismiss());
  await page.getByRole("button",{name:"Kuyruktaki kaydı sil",exact:true}).click();
  assert.equal((await call("/api/jobs/"+id,{headers:auth(app)})).status,200);
  page.once("dialog", d => d.accept());
  await page.getByRole("button",{name:"Kuyruktaki kaydı sil",exact:true}).click();
  await page.getByText("Kayıt silindi.").waitFor();
  assert.equal((await call("/api/jobs/"+id,{headers:auth(app)})).status,404);
  assert.equal(sha(fs.readFileSync(file)),state.sha256);
  assert.deepEqual(uiErrors,[]);
  assert.deepEqual(outside,[]);
  const result={environment:"Miniflare / workerd local; no Cloudflare deployment",
    browser:"headless Chromium 390x740; not a physical phone", staged_worker_seconds: w.worker_seconds,
    worker_start_to_browser_download_seconds:Math.round((Date.now()-start)/10)/100,
    worker_continuous:continuous,cpu:true, sha256:sha(data), bytes:data.length, khronos:{errors:0,warnings:0},
    upload_to_download_seconds:endToEndSeconds, offline_reject_seconds:offlineRejectSeconds, queue_ms:state.queue_ms, production_and_worker_delivery_ms:state.production_ms, accepted_when_worker_recent:true, rejects_instead_of_waiting_when_worker_offline:true, rejects_second_unique_job:true,explicit_delete_keeps_browser_download:true,resumes_after_reload_without_stored_token:true,deduplication:true,role_isolation:true,second_claim_refused:true,
    invalid_inputs_rejected:true,unauthorized_input_refused:true, external_browser_requests:0};
  fs.writeFileSync(path.join(out,"result.json"),JSON.stringify(result,null,2)+"\n");
  console.log(JSON.stringify(result));
}
main().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  clearTimeout(productionTimer);
  if (child && child.exitCode===null && child.signalCode===null) {
    const end=once(child,"exit");child.kill("SIGTERM");await end;
  }
  if(browser)await browser.close();
  await mf.dispose();
});
