import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import fs from 'node:fs'; import path from 'node:path'; import assert from 'node:assert/strict';
const [modules,html,input]=process.argv.slice(2);
const {chromium}=createRequire(path.resolve(modules,'package.json'))('playwright');
const b=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try{
 const p=await b.newPage({offline:true,acceptDownloads:true});p.setDefaultTimeout(15000);
 await p.goto(pathToFileURL(path.resolve(html)).href);
 await p.locator('#rigFile').setInputFiles(input);
 await p.waitForFunction(()=>document.querySelector('#animatedModel').loaded&&document.querySelector('#rigClip').options.length>0);
 const result=await p.locator('#animatedModel').evaluate(v=>({clips:[...v.availableAnimations],orientation:v.orientation,paused:v.paused}));
 assert.ok(result.clips.length>=1);assert.equal(result.orientation,'0deg 0deg 0deg');
 assert.equal(await p.locator('#rigClip').evaluate(x=>x.hidden),false);
 const promise=p.waitForEvent('download');await p.locator('#saveRig').click();const file=await promise;
 assert.ok(fs.readFileSync(await file.path()).equals(fs.readFileSync(input)));
 console.log(JSON.stringify({...result,exact:true},null,2));
}finally{await b.close()}
