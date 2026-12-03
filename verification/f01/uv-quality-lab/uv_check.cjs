const fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),{chromium}=require('playwright'),v=require('gltf-validator');
const [html,d]=process.argv.slice(2);
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
(async()=>{
 const out=[];const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
 try{
  for(const name of ['warrior','mercury']){
   const p=path.join(d,name,'uv.glb'),b=fs.readFileSync(p),r=await v.validateBytes(new Uint8Array(b));assert.deepEqual([r.issues.numErrors,r.issues.numWarnings],[0,0]);
   const n=b.readUInt32LE(12),j=JSON.parse(b.subarray(20,20+n)),p0=j.meshes[0].primitives[0];assert(p0.attributes.TEXCOORD_0!==undefined);
   assert.equal(j.images.length,1);assert(j.materials[0].pbrMetallicRoughness.baseColorTexture);
   const page=await browser.newPage({offline:true,viewport:{width:900,height:460},acceptDownloads:true});
   const alerts=[],net=[],errs=[];
   page.on('dialog',e=>{alerts.push(e.message());e.accept()});page.on('pageerror',e=>errs.push(e.message));page.on('request',e=>{if(/^https?:/.test(e.url()))net.push(e.url())});
   await page.goto(pathToFileURL(path.resolve(html)).href);
   await page.locator('#forgeAiFile').setInputFiles(p);
   await Promise.race([page.waitForFunction(()=>parts[0]?.type==="aiMesh",null,{timeout:6000}).catch(()=>{}),new Promise(f=>setTimeout(f,3500))]);
   const a=await page.evaluate(()=>({imported:parts[0]?.type==='aiMesh',message:document.getElementById("msg")?.textContent,keys:Object.keys(parts[0]?.geometry??{})}));
   if(a.imported){
     const pending=page.waitForEvent('download');await page.locator('#save').evaluate(s=>s.click());
     const target=path.join(d,name,'editor-uv-export.glb');await (await pending).saveAs(target);
     const raw=fs.readFileSync(target),l=raw.readUInt32LE(12),json=JSON.parse(raw.subarray(20,20+l));
     a.export_has_texture=Boolean(json.images?.length);
     const vv=await v.validateBytes(new Uint8Array(raw));a.export_khronos=[vv.issues.numErrors,vv.issues.numWarnings];
     await page.screenshot({path:path.join(d,name,'uv-editor.png')});
   }
   assert.deepEqual(net,[]);assert.deepEqual(errs,[]);
   out.push({name,sha256:sha(b),khronos:[0,0],uv_primitive:p0.attributes,editor:a,alerts});
   await page.close();
  }
  console.log(JSON.stringify(out,null,2))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
