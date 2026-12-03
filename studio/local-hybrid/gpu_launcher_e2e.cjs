"use strict";
// Real local browser regression: an explicit CPU-only GPU candidate must not
// stop the queue. Uses the real CPU runtime and verifies the downloaded GLB.
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const {spawn,execFileSync}=require("node:child_process"),{createHash}=require("node:crypto"),{once}=require("node:events");
const {chromium}=require("playwright"),{validateBytes}=require("gltf-validator");
const [executablePath,assets,interpreter,image,out]=process.argv.slice(2).map(p=>path.resolve(p));
const entry=path.join(__dirname,"launch.py"),runtime=path.join(out,"new-runtime"),queue=path.join(out,"new-queue");
async function main(){
 assert.equal(fs.existsSync(runtime),false);
 const browser=await chromium.launch({executablePath,args:["--no-sandbox"]});
 const child=spawn("python3",["-u",entry,"--runtime",runtime,"--assets",assets,"--reuse-python",interpreter,
  "--gpu-python",interpreter,"--queue-directory",queue,"--port","0","--low-memory"],{stdio:["ignore","pipe","pipe"]});
 let stdout="",stderr="",timer;
 child.stderr.on("data",x=>{stderr+=String(x);});
 const external=[];
 const promise=new Promise((resolve,reject)=>{
  timer=setTimeout(()=>reject(Error("First launch timed out: "+stderr)),65000);
  child.stdout.on("data",x=>{
   stdout+=String(x);
   const match=stdout.match(/^http:\/\/127\.0\.0\.1:\d+$/m);
   if(match)resolve(match[0]);
  });
  child.once("exit",(code,signal)=>reject(Error("Launcher exited: "+code+"/"+signal+" "+stderr)));
 });
 try{
  const url=await promise.finally(()=>clearTimeout(timer));
  assert.ok(stderr.includes("CPU ön kontrolü geçti.")); assert.ok(stderr.includes("cuda-build-unavailable"));
  const page=await browser.newPage({viewport:{width:390,height:780},acceptDownloads:true});
  page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(url+"/"))external.push(r.url())});
  await page.goto(url);
  assert.equal(await page.locator("main").getAttribute("data-mode"),"queue");
  await page.locator("#photo").setInputFiles(image);
  const started=Date.now();
  const d=page.waitForEvent("download",{timeout:130000});d.catch(()=>{});
  await page.locator("#job button").click();
  const glb=path.join(out,"first.glb");await (await d).saveAs(glb);
  const ms=Date.now()-started;
  const raw=fs.readFileSync(glb),sha256=createHash("sha256").update(raw).digest("hex");
  const report=await validateBytes(new Uint8Array(raw));
  assert.ok(raw.length > 28);assert.deepEqual([report.issues.numErrors,report.issues.numWarnings],[0,0]);
  await page.getByText("GLB indirildi. Aygıt: cpu.",{exact:true}).waitFor();
  await page.getByRole("heading",{name:"Yerel işlerim"}).waitFor();
  await page.screenshot({path:path.join(out,"first-launch.png"),fullPage:true});
  assert.deepEqual(external,[]);
  const checked=JSON.parse(execFileSync("python3",[entry,"--runtime",runtime,"--gpu-python",interpreter,"--check-only"],{encoding:"utf8",timeout:30000}));
  assert.deepEqual(checked,{ready:true,device:"cpu",local_only:true,verified_assets:4,gpu_status:"cuda-build-unavailable"});
  const mode=execFileSync("python3",["-c","import sqlite3,json,sys; c=sqlite3.connect(sys.argv[1]); print(json.loads(c.execute('select report from jobs').fetchone()[0])['cpu_weights_loader'])",path.join(queue,"jobs.sqlite3")],{encoding:"utf8"}).trim();
  assert.equal(mode,"mmap");
  const results={clean_runtime_directory:true,local_assets:true,reused_cpu_python:true,preflight:checked,queue_mode:true,loader:mode,sha256,bytes:raw.length,khronos:{errors:0,warnings:0},seconds:ms/1000,external_browser_requests:0};
  fs.writeFileSync(path.join(out,"results.json"),JSON.stringify(results,null,2)+"\n");console.log(results);
 }finally{
  if(child.exitCode===null&&!child.signalCode){const ended=once(child,"exit");child.kill("SIGTERM");await ended;}
  await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
