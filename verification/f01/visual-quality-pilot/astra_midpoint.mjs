import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const req=createRequire(path.resolve(process.env.FORGE_LAB_NODE_MODULES,'package.json'));
const {chromium}=req('playwright');
const [html,glb,d]=process.argv.slice(2);
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
assert.equal(sha(html),'1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115');
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
try{
 const page=await browser.newPage({viewport:{width:800,height:360},offline:true,acceptDownloads:true});
 const errs=[],net=[];page.on('pageerror',e=>errs.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))net.push(r.url())});
 await page.goto(pathToFileURL(path.resolve(html)).href);
 await page.locator('#rigFile').setInputFiles(glb);
 const v=page.locator('#animatedModel'),sel=page.locator('#rigClip');
 await page.waitForFunction(()=>document.querySelector('#rigDialog').open&&document.querySelector('#animatedModel').loaded&&document.querySelector('#rigClip').options.length===5);
 assert.deepEqual((await sel.locator('option').evaluateAll(a=>a.map(t=>t.value))).sort(),['attack','death','hurt','idle','walk']);
 const rows=[];
 for(const name of ['idle','walk','attack','hurt','death']){
   await sel.selectOption(name);
   await page.waitForFunction(n=>{const x=document.querySelector('#animatedModel');return x.animationName===n&&x.currentTime>.03},name);
   await v.evaluate(x=>{x.pause();x.currentTime=x.duration/2});
   await page.evaluate(()=>new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(res))));
   const state=await v.evaluate(x=>({name:x.animationName,duration:x.duration,midpoint:x.currentTime}));
   assert.equal(state.name,name);assert(state.duration>0);assert(Math.abs(state.midpoint-state.duration/2)<.015);
   const f=path.join(d,'astra-'+name+'.png');await v.screenshot({path:f});rows.push({...state,screenshot_sha:sha(f)});
 }
 assert(new Set(rows.map(x=>x.screenshot_sha)).size>=4);
 assert.deepEqual(errs,[]);assert.deepEqual(net,[]);
 console.log(JSON.stringify({fixture_sha:sha(glb),editor_sha:sha(html),frames:rows,js_errors:0,network:0},null,2));
}finally{await browser.close();}
