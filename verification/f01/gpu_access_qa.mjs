import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFileSync,writeFileSync,mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';
const out='gpu-web-result';mkdirSync(out,{recursive:true});
const file=readFileSync('verification/f01/gpu-access.html');
const server=createServer((req,res)=>{res.setHeader('Content-Type','text/html; charset=utf-8');res.end(file)});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
try {
  for(const mode of ['software','disabled']){
    const args=mode==='software'?['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']:['--disable-webgpu'];
    const browser=await chromium.launch({headless:true,args});
    try {
      const page=await browser.newPage({viewport:{width:390,height:844},acceptDownloads:true});
      await page.goto('http://127.0.0.1:'+server.address().port);
      // The negative case explicitly removes API exposure; it is a UI guard test.
      if(mode==='disabled')await page.evaluate(()=>Object.defineProperty(navigator,'gpu',{value:undefined,configurable:true}));
      await page.locator('#run').click();
      await page.waitForFunction(()=>window.forgeGpuResult!==undefined,{timeout:30000});
      const r=await page.evaluate(()=>window.forgeGpuResult);
      writeFileSync(out+'/'+mode+'.json',JSON.stringify(r,null,2));
      await page.screenshot({path:out+'/'+mode+'.png',fullPage:true});
      assert.equal(r.actual3DInference,false);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
      const download=page.waitForEvent('download');await page.locator('#save').click();await (await download).saveAs(out+'/'+mode+'-export.json');
      assert.deepEqual(JSON.parse(readFileSync(out+'/'+mode+'-export.json','utf8')),r);
      if(mode==='disabled'){assert.equal(r.computePassed,false);assert.equal(r.webgpu,false)}
      else{assert.equal(r.computePassed,true);assert.equal(r.cases.length,2);assert.ok(r.cases.every(c=>c.reps.length===2));assert.equal(r.hardware,'software')}
    }finally{await browser.close()}
  }
}finally{server.close()}
