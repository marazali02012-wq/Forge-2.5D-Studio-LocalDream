"use strict";
// Run with NODE_PATH pointing at a local installation of playwright and gltf-validator.
// Arguments: Chromium executable, runtime directory, teapot jpg, turtle jpg, evidence directory.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const {createHash}=require("node:crypto"), {spawn}=require("node:child_process");
const {chromium}=require("playwright"), validator=require("gltf-validator");
const [executablePath,runtime,teapot,turtle,evidence]=process.argv.slice(2).map(p=>path.resolve(p));
const prior=["51554d5e90c677b3e1494443970bca57fbc0e75ab0b736051e4da4140c214669","3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae"];
const sha=b=>createHash("sha256").update(b).digest("hex");
function launch(queue){
 const args=["-u",path.join(__dirname,"local_link.py"),"--runtime",runtime,"--port","0"];
 if(queue)args.push("--queue-directory",path.join(evidence,"spool"));
 const proc=spawn("python3",args,{stdio:["ignore","pipe","inherit"]});
 return new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{proc.kill();reject(Error("No loopback address"))},7000);
  proc.once("exit",code=>{clearTimeout(timer);reject(Error("Server exited: "+code))});
  proc.stdout.once("data",line=>{ clearTimeout(timer);resolve([proc,String(line).trim()]) });
 });
}
async function main(){
 const browser=await chromium.launch({executablePath,args:["--no-sandbox"]});
 let proc;
 const checks={external_requests:[],outputs:[]};
 try{
  let url;[proc,url]=await launch(true);
  const pages=await Promise.all([{width:1120,height:740},{width:390,height:780}].map(async viewport=>{
   const context=await browser.newContext({viewport,acceptDownloads:true});
   const page=await context.newPage();
   page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(url+"/"))checks.external_requests.push(r.url())});
   await page.addInitScript(()=>{
    const fetchOriginal=globalThis.fetch;
    globalThis.fetch=async (...args)=>{
     const response=await fetchOriginal(...args);
     if(args[0]==="/jobs" && response.status===202)globalThis.__jobId=(await response.clone().json()).id;
     return response;
    };
   });
   await page.goto(url);return page;
  }));
  async function query(p,route){
   const token=await p.locator("main").getAttribute("data-token");
   return (await p.request.get(url+route,{headers:{"X-Forge-Token":token}})).status();
  }
  async function run(p,source,name,index,queued){
   await p.locator("#photo").setInputFiles(source);
   const dispatch=p.waitForResponse(r=>r.request().method()==="POST"&&r.url()===url+(queued?"/jobs":"/generate"),{timeout:150000});
   const download=p.waitForEvent("download",{timeout:150000});download.catch(()=>{});
   await p.locator("button").click();
   const r=await dispatch;
   assert.equal(r.status(),queued?202:200);
   if(queued)await p.waitForFunction(()=>typeof globalThis.__jobId==="string");
   const jid=queued?await p.evaluate(()=>globalThis.__jobId):null;
   const output=(async()=>{
    const d=await download;const dest=path.join(evidence,name+".glb");await d.saveAs(dest);
    const bytes=fs.readFileSync(dest);
    const report=await validator.validateBytes(new Uint8Array(bytes));
    const digest=sha(bytes);
    if(index===1)assert.equal(digest,prior[index]);assert.equal(report.issues.numErrors,0);assert.equal(report.issues.numWarnings,0);
    await p.getByText("GLB indirildi. Aygıt: cpu.",{exact:true}).waitFor();
    await p.screenshot({path:path.join(evidence,name+".png"),fullPage:true});
    return {name,bytes:bytes.length,sha256:digest,errors:0,warnings:0};
   })();output.catch(()=>{});
   return {jid,output};
  }
  const start=Date.now();
  const [a,b]=await Promise.all([run(pages[0],teapot,"queue-teapot-desktop",0,true),run(pages[1],turtle,"queue-turtle-narrow",1,true)]);
  assert.notEqual(a.jid,b.jid);
  const cross=async()=>Promise.all([query(pages[0],"/jobs/"+b.jid),query(pages[0],"/jobs/"+b.jid+"/download"),query(pages[1],"/jobs/"+a.jid),query(pages[1],"/jobs/"+a.jid+"/download")]);
  checks.cross_owner_before=await cross();assert.deepEqual(checks.cross_owner_before,[404,404,404,404]);
  checks.outputs=await Promise.all([a.output,b.output]);checks.queue_seconds=(Date.now()-start)/1000;
  checks.cross_owner_after=await cross();assert.deepEqual(checks.cross_owner_after,[404,404,404,404]);
  const closed=new Promise(resolve=>proc.once("exit",resolve));proc.kill("SIGINT");await closed;
  [proc,url]=await launch(false);
  const p=pages[0];await p.goto(url);assert.equal(await p.locator("main").getAttribute("data-mode"),"direct");
  const direct=await run(p,turtle,"direct-turtle",1,false);checks.outputs.push(await direct.output);
  const directTea=await run(p,teapot,"direct-teapot",0,false);checks.outputs.push(await directTea.output);
  assert.equal(checks.outputs[0].sha256,checks.outputs[3].sha256);
  assert.deepEqual(checks.external_requests,[]);
  fs.writeFileSync(path.join(evidence,"browser-results.json"),JSON.stringify(checks,null,2)+"\n");console.log(checks);
 }finally{
  proc?.kill("SIGINT");await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
