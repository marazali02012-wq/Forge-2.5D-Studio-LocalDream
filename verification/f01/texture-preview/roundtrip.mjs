import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
const [deps,html,dir,mode]=process.argv.slice(2);
const {chromium}=createRequire(path.resolve(deps,'package.json'))('playwright');
const {validateBytes}=createRequire(path.resolve(deps,'package.json'))('gltf-validator');
const hash=b=>createHash('sha256').update(b).digest('hex');
const metadata=b=>JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
const b=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
const rows=[];
const cases=mode==='red'?['dancer-21-uv']:['dancer-21-uv','lion-22-uv','hinge-24','vase-23'];
try{
 for(const name of cases){
  const p=await b.newPage({offline:true,acceptDownloads:true,viewport:{width:1050,height:720}});
  p.setDefaultTimeout(12000);
  const alerts=[],errors=[],external=[];
  p.on('dialog',async d=>{alerts.push([d.type(),d.message()]);await d.accept()});
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
  await p.goto(pathToFileURL(path.resolve(html)).href);
  const prior=await p.evaluate(()=>JSON.stringify(parts));
  const file=path.join(dir,'fixtures',name+'.glb');
  const original=fs.readFileSync(file), uv=name.endsWith('-uv');
  const input=uv&&mode!=='red'?'#forgeAiRawFile':'#forgeAiFile';
  await p.locator(input).setInputFiles(file);
  await p.waitForFunction(s=>document.querySelector(s).value==='',input);
  let output,view;
  if(uv){
   assert.equal(await p.locator('#rigDialog').evaluate(x=>x.open),true,'Valid textured GLB must open in the original-file viewer; alerts: '+JSON.stringify(alerts));
   await p.waitForFunction(()=>document.querySelector('#animatedModel').loaded===true);
   view=await p.locator('#animatedModel').evaluate(x=>({loaded:x.loaded,displayedTexture:!!x.model?.materials?.[0]?.pbrMetallicRoughness?.baseColorTexture?.texture,animations:x.availableAnimations.length,orientation:x.orientation}));
   assert.equal(view.displayedTexture,true);
   assert.equal(view.orientation,'-90deg -90deg 0deg');
   assert.equal(await p.evaluate(()=>JSON.stringify(parts)),prior,'Preview must not change the editable project');
   for(const [index,az] of [0,45,90,180,270].entries()){
    await p.locator('#animatedModel').evaluate((x,a)=>{x.cameraOrbit=a+'deg 78deg auto';x.jumpCameraToGoal()},az);
    await p.waitForTimeout(120);
    await p.locator('#animatedModel').screenshot({path:path.join(dir,name+'-'+index+'.png')});
   }
   const dl=p.waitForEvent('download');
   await p.locator('#saveRig').click();
   const d=await dl; const saved=path.join(dir,name+'-saved.glb');await d.saveAs(saved);output=fs.readFileSync(saved);
   assert.ok(output.equals(original),'Original GLB must be byte-identical');
   await p.locator('#closeRig').click();
   assert.equal(await p.locator('#rigDialog').evaluate(x=>x.open),false);
   await p.waitForFunction(()=>!document.querySelector('#saveRig').hasAttribute('href'));
  }else{
   assert.equal(await p.evaluate(()=>parts[0]?.type),'aiMesh');
   assert.equal(await p.locator('#rigDialog').evaluate(x=>x.open),false);
   const dl=p.waitForEvent('download');
   await p.locator('#save').evaluate(x=>x.click());const d=await dl;
   const saved=path.join(dir,name+'-saved.glb');await d.saveAs(saved);output=fs.readFileSync(saved);
  }
  const a=metadata(original),c=metadata(output);
  const face=j=>j.accessors[j.meshes[0].primitives[0].indices].count/3;
  assert.equal(face(c),face(a));assert.equal(c.textures?.length??0,uv?1:0);
  const vr=await validateBytes(new Uint8Array(output));
  assert.equal(vr.issues.numErrors,0);assert.equal(vr.issues.numWarnings,0);
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  rows.push({name,inputSha:hash(original),outputSha:hash(output),triangles:face(c),textures:c.textures?.length??0,view,errors:vr.issues.numErrors,warnings:vr.issues.numWarnings,externalRequests:external.length,alerts});
  await p.close();
 }
 if(mode!=='red'){
  const p=await b.newPage({offline:true});
  const alerts=[];p.on('dialog',async d=>{alerts.push(d.message());await d.accept()});
  await p.goto(pathToFileURL(path.resolve(html)).href);
  await p.locator('#forgeAiFile').setInputFiles({name:'broken.glb',mimeType:'model/gltf-binary',buffer:Buffer.alloc(64)});
  await p.waitForFunction(()=>document.querySelector('#forgeAiFile').value==='');
  assert.equal(await p.locator('#rigDialog').evaluate(x=>x.open),false);
  assert.match(alerts[0],/Geçersiz GLB başlığı/);
  rows.push({negative:'broken GLB rejected',alerts});await p.close();
 }
 console.log(JSON.stringify(rows,null,2));
}finally{await b.close()}
