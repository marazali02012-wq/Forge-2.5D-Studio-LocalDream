"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs");
const {pathToFileURL}=require("node:url"),{chromium}=require("playwright");
(async()=>{
 const [exec,html,model,evidence]=process.argv.slice(2);
 const b=await chromium.launch({executablePath:exec,args:["--no-sandbox","--enable-unsafe-swiftshader","--use-angle=swiftshader"]});
 try {
  const p=await b.newPage({viewport:{width:740,height:360},hasTouch:true,isMobile:true,offline:true});
  const errors=[], requests=[];
  p.on("pageerror",e=>errors.push(e.message));p.on("request",r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  p.on("dialog",d=>d.type()==="confirm"?d.accept():(errors.push(d.message()),d.dismiss()));
  await p.goto(pathToFileURL(html).href);
  await p.locator("#forgeAiFile").setInputFiles(model);
  await p.waitForFunction(()=>parts[0]?.type==="aiMesh"&&validPart(parts[0]),null,{timeout:14000});
  const result=await p.evaluate(()=>({triangles:parts[0].geometry.i.length/3,vertices:parts[0].geometry.v.length/3}));
  await p.screenshot({path:evidence});
  assert.ok(result.triangles>0);assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  console.log(JSON.stringify({viewport:"740x360 touch Chromium",...result,errors,requests}));
 } finally {await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
