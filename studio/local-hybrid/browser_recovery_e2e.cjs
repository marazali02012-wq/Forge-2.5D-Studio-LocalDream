"use strict";
// Uses existing local Playwright and gltf-validator. Only the fixture server is stopped.
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const {spawn}=require("node:child_process"),{createHash}=require("node:crypto"),{once}=require("node:events");
const {chromium}=require("playwright"),{validateBytes}=require("gltf-validator");
const [executablePath,runtime,teapot,turtle,evidence]=process.argv.slice(2).map(p=>path.resolve(p));
const hashes={teapot:"51554d5e90c677b3e1494443970bca57fbc0e75ab0b736051e4da4140c214669",turtle:"3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae"};
const spool=path.join(evidence,"spool"),scratch=path.join(spool,"jobs.work");
const report={external_requests:0,outputs:[]};
async function start(port){
 const proc=spawn("python3",["-u",path.join(__dirname,"local_link.py"),"--runtime",runtime,"--port",String(port),
  "--queue-directory",spool],{stdio:["ignore","pipe","inherit"]});
 let timer;
 const ready=await Promise.race([once(proc.stdout,"data").then(([m])=>String(m).trim()),once(proc,"exit").then(([c])=>{throw Error("Server startup: "+c)}),
  new Promise((_,reject)=>{timer=setTimeout(()=>{proc.kill();reject(Error("Server startup timed out"))},8000)})]).finally(()=>clearTimeout(timer));
 return [proc,ready];
}
async function stop(proc,signal){const exited=once(proc,"exit");proc.kill(signal);return exited}
async function capture(page,download,name,expected){
 const dest=path.join(evidence,name+".glb");await download.saveAs(dest);
 const bytes=fs.readFileSync(dest),sha256=createHash("sha256").update(bytes).digest("hex");
 const v=await validateBytes(new Uint8Array(bytes));assert.equal(sha256,expected);
 assert.deepEqual([v.issues.numErrors,v.issues.numWarnings],[0,0]);
 report.outputs.push({name,sha256,bytes:bytes.length,errors:0,warnings:0});
}
async function until(check,timeout=220000){
 const end=Date.now()+timeout;
 while(Date.now()<end){if(await check())return;await new Promise(r=>setTimeout(r,150))}
 throw Error("Expected queue state timed out");
}
async function run(){
 const browser=await chromium.launch({executablePath,args:["--no-sandbox"]});
 let proc,url;
 try{
  [proc,url]=await start(0);
  const contexts=await Promise.all([1080,390].map(width=>browser.newContext({viewport:{width,height:780},acceptDownloads:true})));
  async function open(c){
   const p=await c.newPage();
   p.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(url+"/"))report.external_requests++});
   await p.addInitScript(()=>{
    const original=fetch;
    globalThis.fetch=async(...args)=>{
     const r=await original(...args);
     if(args[0]==="/jobs"&&r.status===202)globalThis.__id=(await r.clone().json()).id;
     return r;
    };
   });
   await p.goto(url);return p;
  }
  const pages=await Promise.all(contexts.map(open));
  const [a,b]=pages;
  async function send(p,source){
   await p.evaluate(()=>{globalThis.__id=null});
   await p.locator("#photo").setInputFiles(source);
   await p.locator("#job button").click();
   await p.waitForFunction(()=>globalThis.__id);
   return p.evaluate(()=>globalThis.__id);
  }
  async function req(p,suffix=""){
   const token=await p.locator("main").getAttribute("data-token");
   return p.request.get(url+"/jobs"+suffix,{headers:{"X-Forge-Token":token}});
  }
  async function state(p,id){
   const r=await req(p,"/"+id);if(!r.ok())throw Error("Status: "+r.status());
   return (await r.json()).state;
  }
  const initial=a.waitForEvent("download",{timeout:220000});initial.catch(()=>{});
  const done=await send(a,teapot);
  await capture(a,await initial,"before-crash-teapot",hashes.teapot);
  const cut=await send(a,turtle), pending=await send(b,turtle);
  await until(()=>fs.existsSync(scratch)&&fs.readdirSync(scratch).some(n=>n.startsWith(".forge-job-")),60000);
  report.before=[await state(a,cut),await state(b,pending)];
  assert.deepEqual(report.before,["running","pending"]);
  const [exitCode,signal]=await stop(proc,"SIGKILL");
  assert.equal(signal,"SIGKILL");report.kill={exitCode,signal};
  await Promise.all(pages.map(p=>p.close()));
  const port=new URL(url).port;
  [proc,url]=await start(port);
  const [a2,b2]=await Promise.all(contexts.map(open));
  report.immediately_after=[await state(a2,cut),await state(b2,pending)];
  assert.deepEqual(report.immediately_after,["running","pending"]);
  const cross=await Promise.all([req(a2,"/"+pending),req(b2,"/"+done+"/download"),req(b2,"/"+cut)]);
  report.cross_owner=cross.map(r=>r.status());assert.deepEqual(report.cross_owner,[404,404,404]);
  await until(async()=>await state(b2,pending)==="done");
  report.final=[await state(a2,cut),await state(b2,pending),await state(a2,done)];
  assert.deepEqual(report.final,["failed","done","done"]);
  assert.equal((await req(a2,"/"+cut+"/download")).status(),409);
  assert.equal(fs.existsSync(scratch),false);
  for(const [p,id,name,expected] of [[a2,done,"after-crash-teapot",hashes.teapot],[b2,pending,"after-crash-turtle",hashes.turtle]]){
   await p.reload();
   const row=p.locator('[data-job-id="'+id+'"]');
   const event=p.waitForEvent("download",{timeout:12000});event.catch(()=>{});
   await row.getByRole("button",{name:"GLB indir"}).click();
   await capture(p,await event,name,expected);
   await p.getByText("GLB indirildi. Aygıt: cpu.",{exact:true}).waitFor();
   await p.screenshot({path:path.join(evidence,name+".png"),fullPage:true});
  }
  assert.equal(report.external_requests,0);
  fs.writeFileSync(path.join(evidence,"results.json"),JSON.stringify(report,null,2)+"\n");
  console.log(report);
 } finally {
  if(proc&&proc.exitCode===null&&!proc.signalCode)await stop(proc,"SIGTERM");
  await browser.close();
 }
}
run().catch(e=>{console.error(e);process.exitCode=1});
