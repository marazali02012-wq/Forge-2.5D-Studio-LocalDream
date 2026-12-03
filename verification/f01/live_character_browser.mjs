// Real editor, authenticated operator smoke test. All private bytes stay on this ephemeral runner.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const home='https://forge-f01-proxy.forge-8ebdafe353b8.workers.dev';
const out=process.env.OUT, original=process.env.IMAGE;
const browser=await chromium.launch({args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try {
  const page=await browser.newPage({viewport:{width:800,height:360},acceptDownloads:true});
  page.on('dialog',d=>d.accept());
  await page.goto(home,{waitUntil:'domcontentloaded'});
  await page.locator('#cleanLive').click();
  await page.locator('#forgeKaggleMode').selectOption('animated');
  await page.locator('#forgeKaggleImage').setInputFiles(original);
  await page.locator('#forgeKaggleServer').fill(home+'/');
  await page.locator('#forgeKaggleAccess').fill(process.env.ACCESS);
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(()=>document.querySelector('#rigDialog').open && document.querySelector('#animatedModel').loaded && document.querySelector('#rigClip').options.length===5,null,{timeout:120000});
  const view=page.locator('#animatedModel'), select=page.locator('#rigClip');
  const clips=await select.locator('option').evaluateAll(opts=>opts.map(o=>o.value).sort());
  assert.deepEqual(clips,['attack','death','hurt','idle','walk']);
  const frame=()=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  for(const clip of clips) {
    await select.selectOption(clip);
    await page.waitForFunction(name=>{const v=document.querySelector('#animatedModel');return v.animationName===name && v.duration>0 && v.currentTime>0;},clip,{timeout:10000});
    await view.evaluate(v=>{v.pause();v.currentTime=v.duration*0.50;});
    await frame();
    await view.screenshot({path:path.join(out,'clip-'+clip+'.png')});
  }
  await select.selectOption('idle');
  await view.evaluate(v=>{v.pause();v.currentTime=0;});
  await frame();
  for(const [az,el] of [[0,85],[90,85],[180,85],[270,85],[0,0],[45,65]]) {
    await view.evaluate((v,[az,el])=>{v.cameraOrbit=az+'deg '+el+'deg auto';v.jumpCameraToGoal();},[az,el]);
    await page.waitForTimeout(180);
    await view.screenshot({path:path.join(out,'view-'+az+'-'+el+'.png')});
  }
  const pending=page.waitForEvent('download'); await page.locator('#saveRig').click();
  const download=await pending, target=path.join(out,'browser.glb'); await download.saveAs(target);
  const digest=name=>crypto.createHash('sha256').update(fs.readFileSync(name)).digest('hex');
  assert.equal(digest(target),digest(path.join(out,'model.glb')));
  console.log(JSON.stringify({actual_live_editor:true,clips:clips.length,views:6,download_hash_matches:true,client:'Chromium 800x360'}));
} finally {await browser.close();}
