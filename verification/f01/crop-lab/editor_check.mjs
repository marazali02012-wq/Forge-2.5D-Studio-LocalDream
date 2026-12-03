import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const req=createRequire(path.resolve(process.env.FORGE_LAB_NODE_MODULES,'package.json'));
const v=req('gltf-validator');
const {chromium}=req('playwright');
const [html,inDir,outDir]=process.argv.slice(2);
fs.mkdirSync(outDir);
function jsonGLB(bytes){
 const data=Buffer.from(bytes);
 assert.equal(data.subarray(0,4).toString(),'glTF');
 return JSON.parse(data.subarray(20,20+data.readUInt32LE(12)).toString());
}
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try{
 const rows=[];
 for(const name of ['bust','horse']){
  const page=await browser.newPage({viewport:{width:820,height:430},offline:true,acceptDownloads:true});
  const errs=[],net=[];
  page.on('pageerror',e=>errs.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))net.push(r.url());});
  page.on('dialog',d=>d.accept());
  await page.goto(pathToFileURL(path.resolve(html)).href);
  const file=path.join(inDir,name+'.glb');
  const bytes=fs.readFileSync(file);
  const j=jsonGLB(bytes);
  const triangles=j.accessors[j.meshes[0].primitives[0].indices].count/3;
  assert.equal((j.animations??[]).length,0);
  assert.equal((j.skins??[]).length,0);
  const r=await v.validateBytes(new Uint8Array(bytes));
  assert.deepEqual([r.issues.numErrors,r.issues.numWarnings],[0,0]);
  await page.locator('#forgeAiFile').setInputFiles(file);
  await page.waitForFunction(n=>parts[0]?.type==='aiMesh'&&parts[0]?.geometry.i.length===n*3,triangles);
  assert.equal(await page.evaluate(()=>validPart(parts[0])),true);
  await page.screenshot({path:path.join(outDir,name+'-editor.png')});
  const save=page.waitForEvent('download');
  await page.locator('#save').click();
  const target=path.join(outDir,name+'-export.glb');
  await (await save).saveAs(target);
  const copy=fs.readFileSync(target);
  const gltf=jsonGLB(copy);
  const rp=await v.validateBytes(new Uint8Array(copy));
  assert.deepEqual([rp.issues.numErrors,rp.issues.numWarnings],[0,0]);
  const primitives=gltf.meshes.flatMap(m=>m.primitives);
  assert.equal(primitives.reduce((n,b)=>n+gltf.accessors[b.indices].count/3,0),triangles);
  assert(primitives.every(b=>b.attributes.COLOR_0!=null));
  assert.deepEqual(errs,[]);
  assert.deepEqual(net,[]);
  rows.push({name,triangles,original_khronos:[0,0],export_khronos:[0,0],
             static:true,export_vertex_color:true,js_errors:errs.length,network:net.length,
             export_bytes_equal:copy.equals(bytes)});
  await page.close();
 }
 console.log(JSON.stringify(rows,null,2));
}finally{await browser.close();}
