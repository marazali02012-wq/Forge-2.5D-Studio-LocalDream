// Forge local decoder, research only. Caller supplies pinned local ONNX and fixtures.
// No remote calls, no provider fallback advertised as GPU, no model quality claim.
const shape=[1,3,40,64,64],count=32768,batch=4096;
export async function readFloats(url,n){
  const res=await fetch(url);if(!res.ok)throw Error('Dosya okunamadı: '+res.status);
  const a=new Float32Array(await res.arrayBuffer());
  if(a.length!==n||!a.every(Number.isFinite))throw Error('Geçersiz tensor');
  return a;
}
export async function testDecoder({base='./',progress=()=>{}}={}){
  const ort=await import(base+'ort/ort.webgpu.min.mjs');
  ort.env.wasm.wasmPaths=new URL(base+'ort/',location.href).href;
  ort.env.wasm.numThreads=crossOriginIsolated?2:1;
  const report={time:new Date().toISOString(),secureContext:isSecureContext,isolated:crossOriginIsolated,wasmThreads:ort.env.wasm.numThreads,actualFull3D:false,productionApproved:false,adapter:null,cases:[],errors:[],hardware:'unverified'};
  let adapter;
  try{adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'});}
  catch(e){report.errors.push({backend:'adapter',error:String(e)});}
  let kernels=0;
  if(adapter){
    const i=adapter.info||{};
    report.adapter={vendor:i.vendor||'',architecture:i.architecture||'',device:i.device||'',description:i.description||'',isFallbackAdapter:i.isFallbackAdapter??adapter.isFallbackAdapter??null,timestampQuery:adapter.features.has('timestamp-query')};
    const desc=Object.values(report.adapter).join(' ').toLowerCase();
    report.hardware=report.adapter.isFallbackAdapter===true||/swiftshader|llvmpipe|lavapipe|software/.test(desc)?'software':(/mali|arm|adreno|qualcomm|intel|nvidia|amd|apple/.test(desc)?'reported-hardware':'unverified');
    ort.env.webgpu.adapter=adapter;
    if(report.adapter.timestampQuery)ort.env.webgpu.profiling={mode:'default',ondata:()=>{kernels++}};
  }
  const points=await readFloats(base+'points.bin',count*3);
  for(const ep of ['wasm','webgpu']){
    if(ep==='webgpu'&&!adapter){report.errors.push({backend:ep,error:'WebGPU adapter yok'});continue}
    let session;
    try{
      let start=performance.now();session=await ort.InferenceSession.create(base+'decoder.onnx',{executionProviders:[ep],graphOptimizationLevel:'all'});
      report[ep+'LoadMs']=performance.now()-start;
      for(const obj of ['chair','flamingo']){
        const planes=await readFloats(base+obj+'/planes.bin',3*40*64*64);
        const reference=await readFloats(base+obj+'/native.bin',count);
        for(let rep=1;rep<=2;rep++){
          progress(ep+' · '+obj+' · '+rep+'/2');
          const before=kernels,result=new Float32Array(count),plane=new ort.Tensor('float32',planes,shape);
          start=performance.now();
          try{
            for(let i=0;i<count;i+=batch){
              const p=new ort.Tensor('float32',points.subarray(i*3,(i+batch)*3),[1,batch,3]);
              let output;
              try{output=await session.run({scene_codes:plane,points:p},['density']);if(output.density.data.length!==batch)throw Error('Density shape');result.set(output.density.data,i);}
              finally{output?.density?.dispose();p.dispose();}
            }
          }finally{plane.dispose();}
          const ms=performance.now()-start;
          let sum=0,correct=0,max=0;
          for(let i=0;i<count;i++){if(!Number.isFinite(result[i]))throw Error('Geçersiz yoğunluk');const err=Math.abs(result[i]-reference[i]);sum+=err;max=Math.max(max,err);correct+=Number((result[i]>=20)===(reference[i]>=20));}
          const mae=sum/count,agreement=correct/count;
          report.cases.push({backend:ep,object:obj,repeat:rep,ms,mae,max,agreement,kernels:kernels-before,pass:mae<=.001&&agreement>=.999});
        }
      }
    }catch(e){report.errors.push({backend:ep,error:String(e).slice(0,300)});}
    finally{if(session)await session.release();}
  }
  const w=report.cases.filter(c=>c.backend==='wasm'),g=report.cases.filter(c=>c.backend==='webgpu');
  report.wasmPass=w.length===4&&w.every(c=>c.pass);
  report.webgpuParityPass=g.length===4&&g.every(c=>c.pass);
  report.gpuDispatchConfirmed=report.webgpuParityPass&&g.every(c=>c.kernels>0);
  report.deviceReportedHardwareWithDispatch=report.hardware==='reported-hardware'&&report.gpuDispatchConfirmed;
  // Even a known vendor string and timestamps do not constitute physical-device attestation.
  report.physicalDeviceIndependentlyVerified=false;
  report.recommendation='no automatic production switch';
  if(report.wasmPass&&report.deviceReportedHardwareWithDispatch){
    const ms=a=>a.reduce((s,c)=>s+c.ms,0)/a.length;
    report.decoderSpeedRatio=ms(w)/ms(g);
    report.recommendation=report.decoderSpeedRatio>1.15?'hardware decoder candidate; full-resolution validation required':'keep WASM/CPU';
  }
  return report;
}
