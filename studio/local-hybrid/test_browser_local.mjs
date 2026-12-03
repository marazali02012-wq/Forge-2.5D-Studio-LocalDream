import {createRequire} from "node:module";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
const [deps,url,source,reference,out]=process.argv.slice(2);
const req=createRequire(path.join(deps,"package.json"));const {chromium}=req("playwright"), {validateBytes}=req("gltf-validator");
function checkHttp(route,method,headers,body){
 return new Promise((resolve,reject)=>{
  const r=http.request(url+route,{method,headers},res=>{res.resume();res.on("end",()=>resolve(res.statusCode));});r.on("error",reject);r.end(body);
 });
}
const b=await chromium.launch({headless:true});
try {
 const p=await b.newPage({acceptDownloads:true,viewport:{width:900,height:720}});p.setDefaultTimeout(15000);
 const errors=[],external=[];p.on("pageerror",e=>errors.push(e.message));p.on("request",r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==url)external.push(r.url())});
 await p.goto(url);
 assert.equal(await checkHttp("/","GET",{Host:"not-local.invalid"}),403);
 const token=await p.locator("main").getAttribute("data-token");
 assert.equal(await checkHttp("/generate","POST",{Origin:"https://not-local.invalid","Content-Type":"image/jpeg","Content-Length":"1","X-Forge-Token":token},"a"),403);
 assert.equal(await checkHttp("/generate","POST",{Origin:url,"Content-Type":"image/jpeg","Content-Length":"1","X-Forge-Token":"wrong"},"a"),403);
 assert.equal(await checkHttp("/generate","POST",{Origin:url,"Content-Type":"image/jpeg","Content-Length":"20971521","X-Forge-Token":token}),413);
 assert.equal(await checkHttp("/generate","POST",{Origin:url,"Content-Type":"text/html","Content-Length":"1","X-Forge-Token":token},"a"),415);
 await p.locator("#photo").setInputFiles(source);
 await p.screenshot({path:path.join(out,"local-ready.png")});
 const dl=p.waitForEvent("download",{timeout:180000});const res=p.waitForResponse(x=>x.url()===url+"/generate",{timeout:180000});
 await p.getByRole("button",{name:"GLB üret ve indir"}).click();
 const response=await res;assert.equal(response.status(),200);
 const downloaded=await dl;await downloaded.saveAs(path.join(out,"browser.glb"));
 const raw=fs.readFileSync(path.join(out,"browser.glb"));
 assert.ok(raw.equals(fs.readFileSync(reference)),"GLB differs from the verified command-line output");
 const digest=createHash("sha256").update(raw).digest("hex");
 assert.equal(response.headers()["x-forge-sha256"],digest);
 assert.equal(response.headers()["x-forge-backend"],"cpu");
 const r=await validateBytes(new Uint8Array(raw));assert.equal(r.issues.numErrors,0);assert.equal(r.issues.numWarnings,0);
 await p.waitForFunction(()=>document.querySelector("#status").textContent.includes("GLB indirildi"));
 await p.screenshot({path:path.join(out,"local-done.png")});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log(JSON.stringify({actual_browser_upload_download:true,backend:"cpu",sha256:digest,cli_exact:true,khronos:[r.issues.numErrors,r.issues.numWarnings],external_requests:0,guards:{host:403,origin:403,token:403,max_upload:413,mime:415}},null,2));
}finally{await b.close()}
