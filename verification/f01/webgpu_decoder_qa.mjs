// Actual pinned ONNX decoder, browser local. Software adapter is never hardware proof.
import {chromium} from 'playwright';
import {createServer} from 'node:http';
import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {resolve,extname} from 'node:path';
const root=resolve('webgpu-decoder-result');
const dist=resolve('node_modules/onnxruntime-web/dist');
const report={cases:[],errors:[],hardware:'software-or-unverified',physical_gpu_verified:false,production_approved:false};
const html='<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Forge real decoder QA</title><h1>Forge WebGPU decoder QA</h1><pre id="report">Diagnostic only</pre>';
const server=createServer((req,res)=>{
  const u=new URL(req.url,'http://localhost'),p=u.pathname;
  res.setHeader('Cross-Origin-Opener-Policy','same-origin');res.setHeader('Cross-Origin-Embedder-Policy','require-corp');
  if(p==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}
  const base=p.startsWith('/ort/')?dist:root;
  const path=resolve(base,p.replace(p.startsWith('/ort/')?'/ort/':'/',''));
  if(!path.startsWith(base+'/')||!existsSync(path)){res.writeHead(404);res.end();return;}
  const types={'.mjs':'text/javascript','.js':'text/javascript','.wasm':'application/wasm','.bin':'application/octet-stream','.onnx':'application/octet-stream'};
  res.setHeader('Content-Type',types[extname(path)]||'application/octet-stream');res.end(readFileSync(path));
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try{
  const page=await browser.newPage({viewport:{width:390,height:844}});
  page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:'+server.address().port);
  await page.evaluate(async()=>{
    const ort=await import('/ort/ort.webgpu.min.mjs');window.ort=ort;
    ort.env.wasm.numThreads=2;ort.env.wasm.wasmPaths='/ort/';
    const adapter=await navigator.gpu?.requestAdapter();
    const info=adapter?.info||{};
    window.gpuInfo={vendor:info.vendor||'',architecture:info.architecture||'',device:info.device||'',description:info.description||'',isFallbackAdapter:info.isFallbackAdapter??null,webgpu:!!adapter,timestampQuery:!!adapter?.features.has('timestamp-query')};
    window.gpuKernels=0;
    if(adapter){
      ort.env.webgpu.adapter=adapter;
      if(adapter.features.has('timestamp-query'))ort.env.webgpu.profiling={mode:'default',ondata:()=>window.gpuKernels++};
    }
    window.getF32=async url=>{const r=await fetch(url);if(!r.ok)throw Error('fetch failed '+r.status);return new Float32Array(await r.arrayBuffer())};
    window.points=await window.getF32('/points.bin');
  });
  report.adapter=await page.evaluate(()=>window.gpuInfo);
  for(const ep of ['wasm','webgpu']){
    try{
      const load=await page.evaluate(async ep=>{const t=performance.now();window.session=await ort.InferenceSession.create('/decoder.onnx',{executionProviders:[ep],graphOptimizationLevel:'all'});return performance.now()-t},ep);
      report[ep+'_load_ms']=load;
      for(const name of ['chair','flamingo']){
        await page.evaluate(async name=>{window.planes=await window.getF32('/'+name+'/planes.bin')},name);
        for(let rep=1;rep<=2;rep++){
          const row=await page.evaluate(async()=>{
            const result=new Float32Array(32768);const t=performance.now(),before=window.gpuKernels;
            const plane=new ort.Tensor('float32',window.planes,[1,3,40,64,64]);
            for(let i=0;i<32768;i+=4096){
              const points=new ort.Tensor('float32',window.points.subarray(i*3,(i+4096)*3),[1,4096,3]);
              const out=await window.session.run({scene_codes:plane,points},['density']);
              if(out.density.data.length!==4096)throw Error('unexpected density shape');
              result.set(out.density.data,i);out.density.dispose();points.dispose();
            }
            plane.dispose();
            if(!result.every(Number.isFinite))throw Error('nonfinite output');
            return {ms:performance.now()-t,kernels:window.gpuKernels-before,values:Array.from(result)};
          });
          const arr=Float32Array.from(row.values);writeFileSync(root+'/'+name+'/'+ep+'-r'+rep+'.bin',Buffer.from(arr.buffer));
          delete row.values;report.cases.push({object:name,backend:ep,repeat:rep,...row});writeFileSync(root+'/browser-report.json',JSON.stringify(report,null,2));
        }
      }
      await page.evaluate(async()=>{await window.session.release();window.session=null});
    }catch(e){report.errors.push({backend:ep,error:String(e).slice(0,500)});}
  }
  await page.evaluate(r=>{document.getElementById('report').textContent=JSON.stringify(r,null,2);document.getElementById('report').style.whiteSpace='pre-wrap';document.getElementById('report').style.overflowWrap='anywhere'},report);
  await page.screenshot({path:root+'/browser.png',fullPage:true});
}finally{
  writeFileSync(root+'/browser-report.json',JSON.stringify(report,null,2));await browser.close();server.close();
}
