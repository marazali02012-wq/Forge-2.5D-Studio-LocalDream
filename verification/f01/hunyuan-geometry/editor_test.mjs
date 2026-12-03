import {createRequire} from "node:module";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
import fs from "node:fs";
import {basename,dirname,join} from "node:path";
import assert from "node:assert/strict";
const [nodeModules,html,...files]=process.argv.slice(2);
const require=createRequire(join(nodeModules,"package.json"));
const {chromium}=require("playwright"), v=require("gltf-validator");
const sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(sha(fs.readFileSync(html)),"1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115");
async function validate(b){
  const j=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
  const p=j.meshes[0].primitives[0];
  const r=await v.validateBytes(new Uint8Array(b));
  return {sha:sha(b),bytes:b.length,vertexCount:j.accessors[p.attributes.POSITION].count,triangleCount:j.accessors[p.indices].count/3,attributes:Object.keys(p.attributes),textures:j.textures?.length??0,errors:r.issues.numErrors,warnings:r.issues.numWarnings,issueCodes:[...new Set(r.issues.messages.map(x=>x.code))]};
}
const b=await chromium.launch({headless:true,args:["--enable-unsafe-swiftshader","--use-angle=swiftshader"]});
const results=[];
try{
for(const file of files){
 const row={file:basename(file),input:await validate(fs.readFileSync(file))};
 const pop=[],errs=[],requests=[];
 const pg=await b.newPage({viewport:{width:1100,height:660},offline:true,acceptDownloads:true});
 pg.on("dialog",async d=>{pop.push([d.type(),d.message()]);await d.accept();});
 pg.on("pageerror",e=>errs.push(e.message)); pg.on("request",r=>{if(/^https?:/.test(r.url()))requests.push(r.url());});
 await pg.goto(pathToFileURL(html).href);
 await pg.locator("#forgeAiFile").setInputFiles(file);
 await pg.waitForFunction(()=>document.querySelector('#forgeAiFile').value==='' );
 row.editor=await pg.evaluate(()=>({loaded:parts[0]?.type==='aiMesh',valid:parts[0]?.type==='aiMesh'&&validPart(parts[0]),triangles:parts[0]?.geometry?.i?.length/3||0}));
 row.dialogs=pop;row.jsErrors=errs;row.networkRequests=requests.length;
 if(row.editor.loaded){
   if(!await pg.evaluate(()=>threeEnabled))await pg.locator("#threeToggle").evaluate(x=>x.click());
   await pg.waitForFunction(()=>threeEnabled&&three?.model?.geometry.attributes.position.count>0);
   await pg.locator("#threeView").screenshot({path:join(dirname(file),basename(file,".glb")+"-editor.png")});
   const dl=pg.waitForEvent("download");await pg.locator("#save").evaluate(x=>x.click());
   const dst=join(dirname(file),basename(file,".glb")+"-forge-export.glb");
   await (await dl).saveAs(dst);
   row.output=await validate(fs.readFileSync(dst));
   assert.equal(row.editor.triangles,row.output.triangleCount);
   assert.equal(row.output.errors,0);
 }
 await pg.close(); results.push(row);
}
}finally{await b.close();}
console.log(JSON.stringify(results,null,2));
