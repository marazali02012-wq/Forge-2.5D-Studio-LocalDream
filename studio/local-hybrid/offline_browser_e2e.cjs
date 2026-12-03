"use strict";
const {spawn}=require("node:child_process"),{once}=require("node:events");
const {readFileSync,writeFileSync}=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {createHash}=require("node:crypto"),{chromium}=require("playwright"),{validateBytes}=require("gltf-validator");
const [executablePath,interpreter,runtime,img,out]=process.argv.slice(2).map(p=>path.resolve(p));
async function run(){
 const browser=await chromium.launch({executablePath,args:["--no-sandbox"]});
 const child=spawn(interpreter,["-u",path.join(__dirname,"launch.py"),"--runtime",runtime,"--port","0"],{stdio:["ignore","pipe","inherit"]});
 let timer, stdout="";
 try{
  const url=await new Promise((resolve,reject)=>{
   timer=setTimeout(()=>reject(Error("Local launcher timed out")),45000);
   child.stdout.on("data",x=>{stdout+=String(x);const m=stdout.match(/^http:\/\/127\.0\.0\.1:\d+$/m);if(m)resolve(m[0]);});
   child.once("exit",code=>reject(Error("Local launcher exited "+code)));
  }).finally(()=>clearTimeout(timer));
  const page=await browser.newPage({viewport:{width:390,height:780},acceptDownloads:true});
  const external=[];page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(url+"/"))external.push(r.url())});
  await page.goto(url);assert.equal(await page.locator("main").getAttribute("data-mode"),"direct");
  await page.locator("#photo").setInputFiles(img);
  const d=page.waitForEvent("download",{timeout:180000});d.catch(()=>{});const started=Date.now();
  await page.locator("#job button").click();
  const dest=path.join(out,"wheelhouse-first.glb");await (await d).saveAs(dest);
  const seconds=(Date.now()-started)/1000;
  const data=readFileSync(dest);const sha256=createHash("sha256").update(data).digest("hex");
  const report=await validateBytes(new Uint8Array(data));
  assert.equal(sha256,"3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae");
  assert.deepEqual([report.issues.numErrors,report.issues.numWarnings],[0,0]);assert.deepEqual(external,[]);
  await page.getByText("GLB indirildi. Aygıt: cpu.",{exact:true}).waitFor();
  await page.screenshot({path:path.join(out,"wheelhouse-first.png"),fullPage:true});
  const result={sha256,bytes:data.length,khronos:{errors:0,warnings:0},seconds,browser_external:0};
  writeFileSync(path.join(out,"browser.json"),JSON.stringify(result,null,2)+"\n");console.log(result);
 }finally{
  if(child.exitCode===null&&!child.signalCode){const ended=once(child,"exit");child.kill("SIGTERM");await ended;}
  await browser.close();
 }
}
run().catch(e=>{console.error(e);process.exitCode=1});
