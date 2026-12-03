import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const req=createRequire(path.resolve(process.env.FORGE_LAB_NODE_MODULES,'package.json'));
const {chromium}=req('playwright'),validator=req('gltf-validator');
const [html,dir]=process.argv.slice(2);
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
assert.equal(sha(fs.readFileSync(html)),'1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115');
const expected={horse:'bc9a824fd802608dda6c7906097aa9d18d4d39941a6eb4fb35b8156491d3172b',
                bust:'83d67e61b7e8efff385326ecac403c0c8d44ac02745c66a18eb15e1edce65d2c'};
function loadGLB(buf){
 const len=buf.readUInt32LE(12),j=JSON.parse(buf.subarray(20,20+len).toString()),
       p=j.meshes[0].primitives[0],base=28+len;
 function attr(index){
   const a=j.accessors[index],v=j.bufferViews[a.bufferView],n={SCALAR:1,VEC3:3,VEC4:4}[a.type],
   [bytes,method,max]= {5121:[1,'readUInt8',255],5123:[2,'readUInt16LE',65535],5125:[4,'readUInt32LE',4294967295],5126:[4,'readFloatLE',1]}[a.componentType];
   const rows=[];for(let i=0;i<a.count;i++){
      const off=base+(v.byteOffset??0)+(a.byteOffset??0)+i*(v.byteStride??n*bytes);
      rows.push(Array.from({length:n},(_,k)=>buf[method](off+bytes*k)/(a.normalized?max:1)));
   }
   return {rows,ct:a.componentType,normalized:!!a.normalized};
 }
 return {coord:attr(p.attributes.POSITION).rows,color:attr(p.attributes.COLOR_0),indices:attr(p.indices).rows.flat(),
         mat:p.material===undefined?null:j.materials[p.material]};
}
function maxdiff(x,y){
 assert.equal(x.length,y.length);let max=0;
 for(let i=0;i<x.length;i++)max=Math.max(max,Math.abs(x[i]-y[i]));
 return max;
}
async function checked(buf){
 const {issues}=await validator.validateBytes(new Uint8Array(buf));
 assert.deepEqual([issues.numErrors,issues.numWarnings],[0,0]);return [0,0];
}
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try{
 const rows=[];
 for(const subject of ['horse','bust']){
  const page=await browser.newPage({viewport:{width:1100,height:660},deviceScaleFactor:1,offline:true,acceptDownloads:true});
  const errs=[],net=[],dialogs=[];
  page.on('pageerror',e=>errs.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))net.push(r.url());});
  page.on('dialog',d=>{dialogs.push(d.message());d.accept();});
  await page.goto(pathToFileURL(path.resolve(html)).href);
  const fn=path.join(dir,subject+'.glb'),raw=fs.readFileSync(fn);
  assert.equal(sha(raw),expected[subject]);
  const g=loadGLB(raw),rgb=g.color.rows.map(x=>x.slice(0,3)).flat();
  const rawCheck=await checked(raw);
  await page.locator('#forgeAiFile').setInputFiles(fn);
  await page.waitForFunction(()=>parts[0]?.type==='aiMesh');
  const rawState=await page.evaluate(()=>({g:parts[0].geometry,valid:validPart(parts[0])}));
  assert.equal(rawState.valid,true);
  const min=[0,1,2].map(k=>Math.min(...g.coord.map(x=>x[k]))), max=[0,1,2].map(k=>Math.max(...g.coord.map(x=>x[k])));
  const scale=2/Math.max(...max.map((x,k)=>x-min[k])), coord=g.coord.flatMap(v=>v.map((x,k)=>(x-(min[k]+max[k])*.5)*scale));
  const importColor=maxdiff(rawState.g.c,rgb),importPos=maxdiff(rawState.g.v,coord);
  assert(importColor<1e-7&&importPos<1e-7);
  assert.deepEqual(rawState.g.i,g.indices);

  assert.equal(await page.evaluate(()=>threeEnabled),false);
  const oldView=page.locator('#'+await page.evaluate(()=>cv.id));
  await page.evaluate(()=>{
    yaw=0;pitch=.04;zoom=2.8;
    window.__old={p:parts[0],prog,uniforms};
    // View-only orientation of a temporary copy. The original retained model
    // is restored bit-for-bit before the independent Three.js measurement.
    parts[0]=orientRawTripo(structuredClone(parts[0]));refresh();
  });
  await oldView.screenshot({path:path.join(dir,subject+'-legacy-stock.png')});
  await page.evaluate(()=>{
    const shaders=gl.getAttachedShaders(prog);
    const v=shaders.find(t=>gl.getShaderParameter(t,gl.SHADER_TYPE)===gl.VERTEX_SHADER);
    const f=shaders.find(t=>gl.getShaderParameter(t,gl.SHADER_TYPE)===gl.FRAGMENT_SHADER);
    const code=gl.getShaderSource(f),q='C*l';
    if(code.split(q).length!==2)throw Error('Legacy light anchor not unique');
    const temp=gl.createProgram(),trial=shader(gl.FRAGMENT_SHADER,code.replace(q,'C'));
    gl.attachShader(temp,v);gl.attachShader(temp,trial);gl.linkProgram(temp);
    if(!gl.getProgramParameter(temp,gl.LINK_STATUS))throw Error('Legacy diagnostic shader failed');
    window.__old.trial=[temp,trial];prog=temp;
    uniforms=Object.fromEntries(Object.keys(uniforms).map(k=>[k,gl.getUniformLocation(temp,k)]));draw();
  });
  await oldView.screenshot({path:path.join(dir,subject+'-legacy-unlit.png')});
  await page.evaluate(()=>{
    const old=window.__old;prog=old.prog;uniforms=old.uniforms;draw();
    gl.deleteProgram(old.trial[0]);gl.deleteShader(old.trial[1]);
  });
  await oldView.screenshot({path:path.join(dir,subject+'-legacy-restored.png')});
  assert(fs.readFileSync(path.join(dir,subject+'-legacy-stock.png')).equals(fs.readFileSync(path.join(dir,subject+'-legacy-restored.png'))));
  await page.evaluate(()=>{parts[0]=window.__old.p;refresh();});
  assert.deepEqual(await page.evaluate(()=>parts[0].geometry),rawState.g);
  // Make no model data change: set an equivalent camera for stock and diagnostics.
  // Raw glTF Z-up is sideways with yaw=0, so align camera by applying a single
  // world transform to the Three mesh for all views, not the imported geometry.
  if(!await page.evaluate(()=>threeEnabled))await page.locator('#threeToggle').evaluate(x=>x.click());
  await page.waitForFunction(()=>threeEnabled&&three?.model?.geometry.attributes.position.count>0);
  const view=page.locator('#threeView');
  const measured=await page.evaluate(()=>{
    yaw=0;pitch=.04;zoom=2.8;
    const {T,model,renderer}=three;
    model.matrixAutoUpdate=false;
    model.matrix.set(0,1,0,0,0,0,1,1.2,1,0,0,0,0,0,0,1);
    // Model mesh positions already include the editor's +1.2 on numeric Y.
    model.matrix.elements[12]=-1.2;
    model.matrixWorldNeedsUpdate=true;
    draw();
    window.__lab={stock:model.material,tone:renderer.toneMapping};
    const m=model.geometry.getAttribute('color').array,g=parts[0].geometry;
    let max=0;for(let i=0;i<g.i.length;i++)for(let k=0;k<3;k++)max=Math.max(max,Math.abs(m[3*i+k]-g.c[3*g.i[i]+k]));
    return {gpuVertexColorMax:max,camera:three.camera.position.toArray(),drawingSize:renderer.getSize(new T.Vector2()).toArray(),tone:renderer.toneMapping};
  });
  assert(measured.gpuVertexColorMax<1e-7);
  await view.screenshot({path:path.join(dir,subject+'-stock.png')});
  await page.evaluate(()=>{three.renderer.toneMapping=three.T.NoToneMapping;draw();});
  await view.screenshot({path:path.join(dir,subject+'-no-tone.png')});
  await page.evaluate(()=>{
    const {T,renderer,model}=three;
    model.material=new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,toneMapped:false});
    renderer.toneMapping=window.__lab.tone;draw();
  });
  await view.screenshot({path:path.join(dir,subject+'-unlit.png')});
  await page.evaluate(()=>{three.model.material.dispose();three.model.material=window.__lab.stock;draw();});
  await view.screenshot({path:path.join(dir,subject+'-restored.png')});
  assert(fs.readFileSync(path.join(dir,subject+'-stock.png')).equals(fs.readFileSync(path.join(dir,subject+'-restored.png'))));
  const geometryStill=await page.evaluate(()=>parts[0].geometry);
  assert.deepEqual(geometryStill,rawState.g);
  const dl=page.waitForEvent('download');await page.locator('#save').evaluate(x=>x.click());
  const p=path.join(dir,subject+'-export.glb');await (await dl).saveAs(p);
  const out=fs.readFileSync(p),e=loadGLB(out),expCheck=await checked(out);
  // Export expands triangles and can deduplicate attributes; use triangle-corner
  // ordering rather than assuming the export preserves arbitrary vertex IDs.
  const colorMax=maxdiff(g.indices.flatMap(i=>g.color.rows[i].slice(0,3)),e.indices.flatMap(i=>e.color.rows[i].slice(0,3)));
  const posMax=maxdiff(g.indices.flatMap(i=>coord.slice(i*3,i*3+3).map((x,k)=>x+(k===1?1.2:0))),e.indices.flatMap(i=>e.coord[i]));
  assert(colorMax<1e-7&&posMax<1e-6);assert.deepEqual(errs,[]);assert.deepEqual(net,[]);
  rows.push({subject,raw_sha:sha(raw),export_sha:sha(out),triangles:g.indices.length/3,raw_unique_vertices:g.coord.length,export_vertices:e.coord.length,
    raw_color_type:g.color.ct,export_color_type:e.color.ct,raw_material:g.mat,export_material:e.mat,importColor,importPos,exportCornerColorMax:colorMax,exportCornerPosMax:posMax,...measured,
    stock_restored_pixel_sha:sha(fs.readFileSync(path.join(dir,subject+'-stock.png'))),legacy_restored_exact:true,rawCheck,expCheck,jsErrors:errs.length,externalRequests:net.length});
  await page.close();
 }
 console.log(JSON.stringify(rows,null,2));
}finally{await browser.close();}
