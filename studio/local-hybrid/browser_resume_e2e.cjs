"use strict";
// NODE_PATH must contain Playwright and Khronos gltf-validator.
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const {spawn}=require("node:child_process"),{createHash}=require("node:crypto"),{once}=require("node:events");
const {chromium}=require("playwright"),{validateBytes}=require("gltf-validator");
const [executablePath,runtime,teapot,turtle,evidence]=process.argv.slice(2).map(p=>path.resolve(p));
const expected=["51554d5e90c677b3e1494443970bca57fbc0e75ab0b736051e4da4140c214669","3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae"];
const profiles=[{width:1080,height:765},{width:390,height:780}];
async function start(port,queue){
 const args=["-u",path.join(__dirname,"local_link.py"),"--runtime",runtime,"--port",String(port)];
 if(queue)args.push("--queue-directory",path.join(evidence,"spool"));
 const proc=spawn("python3",args,{stdio:["ignore","pipe","inherit"]});
 let timer;
 const ready=await Promise.race([once(proc.stdout,"data").then(([m])=>String(m).trim()),
  once(proc,"exit").then(([c])=>{throw Error("Server startup: "+c)}),
  new Promise((_,reject)=>{timer=setTimeout(()=>{proc.kill();reject(Error("Server startup timed out"))},8000)})])
  .finally(()=>clearTimeout(timer));
 return [proc,ready];
}
async function stop(proc){const exited=once(proc,"exit");proc.kill("SIGTERM");await exited}
const report={external_requests:0,outputs:[]};
async function capture(page,trigger,name,index){
 const d=page.waitForEvent("download",{timeout:210000});d.catch(()=>{});
 await trigger();
 const dest=path.join(evidence,name+".glb");await (await d).saveAs(dest);
 const raw=fs.readFileSync(dest), sha256=createHash("sha256").update(raw).digest("hex");
 const v=await validateBytes(new Uint8Array(raw));assert.equal(sha256,expected[index]);
 assert.deepEqual([v.issues.numErrors,v.issues.numWarnings],[0,0]);
 await page.getByText("GLB indirildi. Aygıt: cpu.",{exact:true}).waitFor();
 await page.screenshot({path:path.join(evidence,name+".png"),fullPage:true});
 report.outputs.push({name,sha256,bytes:raw.length,errors:0,warnings:0});
}
async function run(){
 const browser=await chromium.launch({executablePath,args:["--no-sandbox"]});
 let proc,url;
 try{
  [proc,url]=await start(0,true);
  const contexts=await Promise.all(profiles.map(viewport=>browser.newContext({viewport,acceptDownloads:true})));
  const open=async context=>{
   const p=await context.newPage();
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
  };
  const browsers=await Promise.all(contexts.map(open));
  for(const [i,p] of browsers.entries())await p.locator("#photo").setInputFiles(i?turtle:teapot);
  await Promise.all(browsers.map(p=>p.locator("#job button").click()));
  const ids=await Promise.all(browsers.map(async p=>{await p.waitForFunction(()=>globalThis.__id);return p.evaluate(()=>globalThis.__id)}));
  const jobs=async (p,suffix="")=>{
   const token=await p.locator("main").getAttribute("data-token");
   return p.request.get(url+"/jobs"+suffix,{headers:{"X-Forge-Token":token}});
  };
  await browsers[0].reload();
  await browsers[0].getByRole("button",{name:"İşe dön"}).waitFor();
  report.reload_visible=true;
  const cross=async pages=>Promise.all(pages.flatMap((p,i)=>["","/download"].map(s=>jobs(p,"/"+ids[1-i]+s).then(r=>r.status()))));
  report.cross_before=await cross(browsers);assert.deepEqual(report.cross_before,[404,404,404,404]);
  async function states(pages){
   return Promise.all(pages.map(async (p,i)=>{
    const data=await (await jobs(p)).json();assert.deepEqual(data.jobs.map(j=>j.id),[ids[i]]);
    return data.jobs[0].state;
   }));
  }
  report.before_restart=await states(browsers);
  assert.ok(report.before_restart.includes("pending"),"Expected work still waiting before restart");
  for(const p of browsers)await p.close();
  await stop(proc);
  const port=new URL(url).port;
  [proc,url]=await start(port,true);
  const reopened=await Promise.all(contexts.map(open));
  report.after_restart=await states(reopened);
  report.cross_after=await cross(reopened);assert.deepEqual(report.cross_after,[404,404,404,404]);
  for(const ctx of contexts){
   const c=(await ctx.cookies()).find(x=>x.name.startsWith("forge_owner_"));
   assert.ok(c.httpOnly&&c.sameSite==="Strict"&&c.expires>Date.now()/1000);
  }
  await Promise.all(reopened.map((p,i)=>capture(p,async()=>{
   const actions=p.locator("#history-list").getByRole("button");
   await actions.click();
  },i?"resumed-turtle":"resumed-teapot",i)));
  await stop(proc);
  [proc,url]=await start(0,false);
  const d=await open(contexts[0]);
  assert.equal(await d.locator("main").getAttribute("data-mode"),"direct");
  assert.equal(await d.locator("#history").isVisible(),false);
  await d.locator("#photo").setInputFiles(turtle);
  await capture(d,()=>d.locator("#job button").click(),"direct-turtle",1);
  assert.equal(report.external_requests,0);
  fs.writeFileSync(path.join(evidence,"results.json"),JSON.stringify(report,null,2)+"\n");
  console.log(report);
 } finally {if(proc&&proc.exitCode===null&&!proc.signalCode)proc.kill("SIGTERM");await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
