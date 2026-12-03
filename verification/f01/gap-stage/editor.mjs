import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import fs from 'node:fs';
import path from 'node:path';import {createHash} from 'node:crypto';
const [deps,html,root]=process.argv.slice(2);
const req=createRequire(path.resolve(deps,'package.json')), {chromium}=req('playwright'), {validateBytes}=req('gltf-validator');
const b=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
const inspect=async p=>{const x=fs.readFileSync(p),v=await validateBytes(new Uint8Array(x));const j=JSON.parse(x.subarray(20,20+x.readUInt32LE(12))),f=j.meshes[0].primitives[0];return {triangles:j.accessors[f.indices].count/3,vertices:j.accessors[f.attributes.POSITION].count,errors:v.issues.numErrors,warnings:v.issues.numWarnings,sha:createHash('sha256').update(x).digest('hex')}};
const rows=[];try{
for(const k of ['animal-27-128','animal-27-192','object-28-128','object-28-192']){
 const f=path.join(root,k+'.glb'),p=await b.newPage({offline:true,acceptDownloads:true,viewport:{width:1050,height:710}});p.setDefaultTimeout(12000);
 const alerts=[],errs=[],external=[];p.on('dialog',async d=>{alerts.push(d.message());await d.accept()});p.on('pageerror',e=>errs.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
 await p.goto(pathToFileURL(html).href);await p.locator('#forgeAiFile').setInputFiles(f);
 await p.waitForFunction(()=>document.querySelector('#forgeAiFile').value==='');
 const row={case:k,input:await inspect(f),imported:await p.evaluate(()=>parts[0]?.type==='aiMesh'&&validPart(parts[0])),alerts,errs,external};
 if(row.imported){
  if(!await p.evaluate(()=>threeEnabled))await p.locator('#threeToggle').evaluate(x=>x.click());
  await p.waitForFunction(()=>threeEnabled&&three.model.geometry.attributes.position.count>0);
  await p.locator('#threeView').screenshot({path:path.join(root,k+'-editor.png')});
  const ev=p.waitForEvent('download');await p.locator('#save').evaluate(x=>x.click());const d=await ev,tmp=path.join(root,k+'-export.glb');await d.saveAs(tmp);row.output=await inspect(tmp);
 }
 rows.push(row);await p.close();
}
console.log(JSON.stringify(rows,null,2));
}finally{await b.close()}
