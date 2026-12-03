import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const [deps,html,fixtures,out,mode]=process.argv.slice(2);
const {chromium}=createRequire(path.resolve(deps,'package.json'))('playwright');
const {validateBytes}=createRequire(path.resolve(deps,'package.json'))('gltf-validator');
function split(b){const n=b.readUInt32LE(12);return [JSON.parse(b.subarray(20,20+n)),b.subarray(20+n)]}
const hash=b=>createHash('sha256').update(b).digest('hex');
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
const results=[];
try{
for(const name of (mode==='red'?['dancer-21-uv']:['dancer-21-uv','lion-22-uv'])){
 const page=await browser.newPage({offline:true,acceptDownloads:true,viewport:{width:1050,height:720}});page.setDefaultTimeout(12000);
 const errors=[],alerts=[],requests=[];page.on('pageerror',e=>errors.push(e.message));page.on('dialog',async d=>{alerts.push(d.message());await d.accept()});page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
 await page.goto(pathToFileURL(path.resolve(html)).href);
 const asset=path.join(fixtures,name+'.glb'), original=fs.readFileSync(asset);
 const origPart=await page.evaluate(()=>JSON.stringify(parts));
 await page.locator('#forgeAiRawFile').setInputFiles(asset);
 await page.waitForFunction(()=>document.querySelector('#animatedModel').loaded);
 assert.equal(await page.locator('#forgeTexTransform').count(),1,'Textured mesh must have transform controls in the actual preview');
 assert.equal(await page.locator('#forgeTexTransform').isVisible(),true);
 const before=await page.locator('#animatedModel').evaluate(x=>x.src);
 for(const [id,value] of Object.entries({forgeTexX:'0.4',forgeTexY:'0.2',forgeTexZ:'-0.1',forgeTexYaw:'30',forgeTexScale:'1.25'})) await page.locator('#'+id).fill(value);
 await page.locator('#forgeTexApply').click();
 await page.waitForFunction(u=>{const v=document.querySelector('#animatedModel');return v.loaded&&v.src!==u},before);
 const loaded=()=>page.locator('#animatedModel').evaluate(v=>!!v.model?.materials?.[0]?.pbrMetallicRoughness?.baseColorTexture?.texture);
 assert.equal(await loaded(),true);
 for(const [i,az] of [0,42,90,180,270].entries()){
  await page.locator('#animatedModel').evaluate((x,a)=>{x.cameraOrbit=a+'deg 77deg auto';x.jumpCameraToGoal()},az);
  await page.waitForTimeout(130);
  await page.locator('#animatedModel').screenshot({path:path.join(out,name+'-edited-'+i+'.png')});
 }
 async function download(sel,file){const evt=page.waitForEvent('download');await page.locator(sel).click();const d=await evt;await d.saveAs(file);return fs.readFileSync(file)}
 const final=path.join(out,name+'-edited.glb'), edited=await download('#forgeTexSave',final);
 const [a,ab]=split(original), [b,bb]=split(edited);
 assert.notEqual(hash(edited),hash(original));
 assert.equal(hash(ab),hash(bb),'Complete BIN chunk, including mesh, texture JPEG and UV, must be unchanged');
 const m=b.nodes.find(n=>n.mesh===0).matrix;
 const close=(x,y)=>Math.abs(x-y)<1e-7;
 const c=Math.sqrt(3)/2*1.25,s=0.5*1.25;
 const expected=[s,0,c,0,c,0,-s,0,0,1.25,0,0,.4,.2,-.1,1];
 assert.ok(m.every((x,i)=>close(x,expected[i])),JSON.stringify(m));
 for(const k of ['images','textures','materials','meshes','bufferViews','accessors'])assert.deepEqual(a[k],b[k]);
 const v=await validateBytes(new Uint8Array(edited));assert.equal(v.issues.numErrors,0);assert.equal(v.issues.numWarnings,0);
 assert.ok((await download('#saveRig',path.join(out,name+'-original.glb'))).equals(original));
 assert.equal(await page.evaluate(()=>JSON.stringify(parts)),origPart);
 await page.locator('#closeRig').click();
 await page.waitForFunction(()=>!document.querySelector('#saveRig').hasAttribute('href')&&!document.querySelector('#animatedModel').src);
 await page.locator('#forgeAiFile').setInputFiles(final);
 await page.waitForFunction(()=>document.querySelector('#rigDialog').open&&document.querySelector('#animatedModel').loaded);
 assert.equal(await loaded(),true);
 assert.ok((await download('#saveRig',path.join(out,name+'-reopened.glb'))).equals(edited));
 assert.deepEqual(errors,[]);assert.deepEqual(alerts,[]);assert.deepEqual(requests,[]);
 results.push({case:name,originalSha:hash(original),editedSha:hash(edited),sameBinaryChunkSha:hash(ab),geometryAndTextureJsonExact:true,matrix:m,reopenedEdited:true,originalStillExact:true,validator:[v.issues.numErrors,v.issues.numWarnings],externalRequests:0});
 await page.close();
}
console.log(JSON.stringify(results,null,2));
}finally{await browser.close()}
