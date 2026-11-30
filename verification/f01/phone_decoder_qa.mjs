import {chromium} from 'playwright';import {createServer} from 'node:http';import {readFileSync,existsSync,writeFileSync,mkdirSync} from 'node:fs';import {resolve,extname} from 'node:path';import assert from 'node:assert/strict';
const root=resolve('phone-decoder-site'),out='phone-decoder-qa';mkdirSync(out,{recursive:true});
const server=createServer((req,res)=>{const p=resolve(root,'.'+(new URL(req.url,'http://localhost').pathname==='/'?'/index.html':new URL(req.url,'http://localhost').pathname));if(!p.startsWith(root+'/')||!existsSync(p)){res.writeHead(404);res.end();return;}res.setHeader('Cross-Origin-Opener-Policy','same-origin');res.setHeader('Cross-Origin-Embedder-Policy','require-corp');res.setHeader('Content-Type',({'.mjs':'text/javascript','.js':'text/javascript','.wasm':'application/wasm','.html':'text/html','.png':'image/png'})[extname(p)]||'application/octet-stream');res.end(readFileSync(p));});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try{
 const page=await browser.newPage({viewport:{width:390,height:844},acceptDownloads:true});
 await page.goto('http://127.0.0.1:'+server.address().port);
 await page.screenshot({path:out+'/before.png',fullPage:true});
 await page.locator('#run').click();
 await page.waitForFunction(()=>window.forgeDecoderReport!==undefined,null,{timeout:240000});
 const r=await page.evaluate(()=>window.forgeDecoderReport);writeFileSync(out+'/report.json',JSON.stringify(r,null,2));await page.screenshot({path:out+'/after.png',fullPage:true});
 assert.equal(r.wasmPass,true);assert.equal(r.webgpuParityPass,true);assert.equal(r.hardware,'software');assert.equal(r.gpuDispatchConfirmed,true);assert.equal(r.deviceReportedHardwareWithDispatch,false);assert.equal(r.actualFull3D,false);assert.equal(r.productionApproved,false);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 const p=page.waitForEvent('download');await page.locator('#save').click();await(await p).saveAs(out+'/export.json');assert.deepEqual(JSON.parse(readFileSync(out+'/export.json','utf8')),r);
}finally{await browser.close();server.close();}
