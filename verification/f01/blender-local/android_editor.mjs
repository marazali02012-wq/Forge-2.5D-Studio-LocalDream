import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {chromium} from 'playwright';
import validator from 'gltf-validator';

const [editor,rig,stat,out]=process.argv.slice(2);
if(!out) throw Error('Usage: node editor_http_result.mjs editor.html rig.glb static.glb out');
fs.mkdirSync(out);
const digest=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const browser=await chromium.launch({headless:true,executablePath:process.env.FORGE_CHROME,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try{
  const page=await browser.newPage({viewport:{width:740,height:360},isMobile:true,hasTouch:true,acceptDownloads:true,offline:true});
  const runtimeErrors=[], network=[];
  page.on('pageerror',e=>runtimeErrors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))network.push(new URL(r.url()).hostname);});
  page.on('dialog',d=>d.accept());
  await page.goto(pathToFileURL(path.resolve(editor)).href);
  await page.locator('#rigFile').setInputFiles(rig);
  await page.waitForFunction(()=>document.querySelector('#rigDialog').open&&document.querySelector('#animatedModel').loaded,null,{timeout:30000});
  const clipControl=page.locator('#rigClip');
  const clips=(await clipControl.locator('option').evaluateAll(a=>a.map(x=>x.value))).sort();
  assert.deepEqual(clips,['attack','death','hurt','idle','walk']);
  for(const clip of clips){
    await clipControl.selectOption(clip);
    await page.waitForFunction(c=>{
      const m=document.getElementById('animatedModel');
      return m.animationName===c&&m.duration>0&&m.currentTime>0;
    },clip,{timeout:10000});
  }
  const view=page.locator('#animatedModel');
  for(const [label,az,el] of [['front',0,85],['right',90,85],['back',180,85],['left',270,85],['angle',45,65]]){
    await view.evaluate((v,[az,el])=>{v.cameraOrbit=az+'deg '+el+'deg auto';v.jumpCameraToGoal();},[az,el]);
    await page.waitForTimeout(200);
    await view.screenshot({path:path.join(out,'archer-'+label+'.png')});
  }
  const download=page.waitForEvent('download');
  await page.locator('#saveRig').click();
  const target=path.join(out,'editor-archer.glb');
  await (await download).saveAs(target);
  assert.equal(digest(fs.readFileSync(target)),digest(fs.readFileSync(rig)));
  const {issues}=await validator.validateBytes(new Uint8Array(fs.readFileSync(target)));
  assert.deepEqual([issues.numErrors,issues.numWarnings],[0,0]);
  await page.locator('#rigDialog').evaluate(d=>d.close());
  // The built editor exposes the same native file-input handlers used by its UI.
  await page.locator('#forgeAiFile').setInputFiles(stat);
  await page.waitForFunction(()=>parts[0]?.type==='aiMesh'&&parts[0]?.geometry.i.length===14076*3);
  const model=await page.evaluate(()=>({triangles:parts[0].geometry.i.length/3,valid:validPart(parts[0])}));
  assert.equal(model.valid,true);
  await page.screenshot({path:path.join(out,'forge-static-editor.png')});
  assert.deepEqual(runtimeErrors,[]);
  assert.deepEqual(network,[]);
  console.log(JSON.stringify({clips,views:5,rig_download_sha256_matches:true,static_editor:model,
                              khronos:{errors:issues.numErrors,warnings:issues.numWarnings},runtimeErrors,network},null,2));
}finally{
  await browser.close();
}
