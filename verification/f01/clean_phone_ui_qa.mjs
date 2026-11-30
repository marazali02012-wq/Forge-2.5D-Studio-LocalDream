import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
const dir='clean-ui-qa';fs.mkdirSync(dir,{recursive:true});
const b=await chromium.launch({args:['--allow-file-access-from-files','--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
const results=[];
try{
for(const [width,height] of [[360,740],[800,360]]){
const p=await b.newPage({viewport:{width,height},deviceScaleFactor:1,hasTouch:true,isMobile:true,acceptDownloads:true});
const errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('dialog',d=>d.accept());
await p.goto('file://'+path.resolve('Forge_R70_34_Studio.html'));
assert(await p.locator('#cleanEmpty').isVisible());assert((await p.locator('#msg').innerText()).startsWith('0 parça'));
assert(await p.locator('#save').isDisabled());assert(!(await p.locator('#source').isVisible()));
assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
await p.screenshot({path:dir+'/'+width+'-empty.png'});
const chooser=p.waitForEvent('filechooser');await p.locator('#cleanImport').click();await (await chooser).setFiles('verification/f01/evidence/models/hamburger-color-mobile.glb');
await p.waitForFunction(()=>document.getElementById('cleanEmpty').hidden && !document.getElementById('save').disabled);
assert(!await p.evaluate(()=>document.getElementById('msg').textContent.includes('WebGL2 yok')));
await p.screenshot({path:dir+'/'+width+'-static.png'});
await p.locator('#rightToggle').click();assert(await p.locator('#rightPanel').isVisible());await p.locator('#rightToggle').click();
const staticDownload=p.waitForEvent('download');await p.locator('#save').click();const sd=await staticDownload;assert(fs.readFileSync(await sd.path()).subarray(0,4).toString()==='glTF');
const rigChooser=p.waitForEvent('filechooser');await p.locator('#cleanRig').click();await (await rigChooser).setFiles('verification/f01/evidence/models-rigged/child-rigged.glb');
await p.waitForFunction(()=>document.getElementById('rigClip').options.length===5 && document.getElementById('animatedModel').modelIsVisible,{},{timeout:60000});
await p.locator('#rigClip').selectOption('walk');await p.waitForTimeout(1500);assert.equal(await p.locator('#rigClip option:checked').innerText(),'Yürüme');
await p.screenshot({path:dir+'/'+width+'-rig.png'});
const raw=fs.readFileSync('verification/f01/evidence/models-rigged/child-rigged.glb');const rd=p.waitForEvent('download');await p.locator('#saveRig').click();assert(raw.equals(fs.readFileSync(await (await rd).path())));
await p.locator('#closeRig').click();await p.locator('#clear').click();assert(await p.locator('#cleanEmpty').isVisible());assert.deepEqual(errors,[]);
results.push({width,height,empty:true,staticImportExport:true,editPanel:true,rigFiveClipsAndIdenticalExport:true,clear:true,pageErrors:errors});await p.close();
}
}finally{await b.close();fs.writeFileSync(dir+'/report.json',JSON.stringify(results,null,2))}
