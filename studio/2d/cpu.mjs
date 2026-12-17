import { execFile } from 'node:child_process';
import { accessSync, constants, statSync } from 'node:fs';
import { mkdtemp, readFile, writeFile, rm, stat } from 'node:fs/promises';
import { isAbsolute, join } from 'node:path';
import { tmpdir } from 'node:os';
import { promisify } from 'node:util';
import { randomInt } from 'node:crypto';
import { fileURLToPath } from 'node:url';

// Optional private, own-host CPU provider. Never download software or weights,
// run an HTTP request, or accept an executable/model/path from a browser.
const run = promisify(execFile);
export const cpuModel=Object.freeze({id:'tiny-sd-cpu',label:'Tiny-SD (CPU)'});
const worker=fileURLToPath(new URL('cpu_worker.py',import.meta.url));
const pngSig = Buffer.from('89504e470d0a1a0a', 'hex');
let running = false;
class CpuError extends Error {
  constructor(status, msg, retryAfter=0) { super(msg); this.status=status; this.retryAfter=retryAfter; }
}
function config(env) {
  const python = env.FORGE2D_CPU_PYTHON;
  const weight = env.FORGE2D_CPU_MODEL;
  if (env.FORGE2D_CPU_MODE !== 'own-host-tiny-sd' || !python || !weight || !isAbsolute(python) || !isAbsolute(weight)) return null;
  try {
    accessSync(python, constants.X_OK); accessSync(weight, constants.R_OK);
    if (!statSync(python).isFile() || !statSync(weight).isDirectory()) return null;
    for (const f of ['unet/diffusion_pytorch_model.safetensors','vae/diffusion_pytorch_model.safetensors','text_encoder/model.safetensors']) {
      if (!statSync(join(weight,f)).isFile() || statSync(join(weight,f)).size < 1_000_000) return null;
    }
  } catch { return null; }
  const limit=(v,d,min,max)=>{const n=Number(v);return Number.isInteger(n)&&n>=min&&n<=max?n:d;};
  return { python, weight, threads:limit(env.FORGE2D_CPU_THREADS,6,1,16), steps:limit(env.FORGE2D_CPU_STEPS,12,4,24), deadline:limit(env.FORGE2D_CPU_TIMEOUT_MS,105000,3000,120000) };
}
export function cpuAvailable(env=process.env) { return config(env)!==null; }
export async function generateCpu(input,env=process.env) {
  const cfg=config(env);
  if (!cfg) throw new CpuError(503,'Kendi sunucundaki CPU modeli yapılandırılmadı.');
  const { prompt, width, height, seed, reference, model, signal } = input;
  if (reference) throw new CpuError(400,'CPU taslak motoru referans görsel almıyor.');
  if (model!==cpuModel.id || typeof prompt!=='string' || !prompt.trim() || Buffer.byteLength(prompt)>1600
      || /[\u0000-\u001F\u007F]/.test(prompt) || ![width,height].every(n=>Number.isInteger(n)&&n>=256&&n<=512&&n%8===0)
      || (seed!==undefined&&(typeof seed!=='number'||!Number.isInteger(seed)||seed<0||seed>2147483647))) throw new CpuError(400,'CPU üretim parametresi geçersiz.');
  if (signal?.aborted) throw new CpuError(504,'CPU üretimi iptal edildi.');
  if (running) throw new CpuError(429,'CPU motoru başka görsel üretiyor.',5);
  running=true;
  let dir;
  try {
    dir=await mkdtemp(join(tmpdir(),'forge2d-cpu-'));
    const output=join(dir,'preview.png');
    const args=join(dir,'input.json');
    await writeFile(args,JSON.stringify({prompt,width,height,seed:seed??randomInt(1,2147483647)}),{mode:0o600,flag:'wx'});
    try {
      await run(cfg.python,[worker,'--model-dir',cfg.weight,'--input',args,'--output',output,'--threads',String(cfg.threads),'--steps',String(cfg.steps)],
        { cwd:dir, env:{ LANG:'C.UTF-8', HOME:dir, HF_HOME:join(dir,'hf'), HF_HUB_OFFLINE:'1', TRANSFORMERS_OFFLINE:'1', 
          HF_HUB_DISABLE_TELEMETRY:'1', OMP_NUM_THREADS:String(cfg.threads), TOKENIZERS_PARALLELISM:'false' }, timeout:cfg.deadline,
          signal, killSignal:'SIGKILL', maxBuffer:512*1024, shell:false });
    } catch(err) {
      if (signal?.aborted || err?.killed || err?.code==='ABORT_ERR') throw new CpuError(504,'CPU üretimi iptal edildi veya zaman aşımına uğradı.');
      throw new CpuError(502,'CPU motoru görsel üretemedi.');
    }
    let bytes;
    try {
      const st=await stat(output);
      if (!st.isFile() || st.size>6*1024*1024) throw Error();
      bytes=await readFile(output);
      if(bytes.length<64||!bytes.subarray(0,8).equals(pngSig)||bytes.toString('ascii',12,16)!=='IHDR'||bytes.readUInt32BE(16)!==width||bytes.readUInt32BE(20)!==height) throw Error();
    } catch { throw new CpuError(502,'CPU motoru geçerli çözünürlükte PNG döndürmedi.'); }
    return { bytes, mime:'image/png', model:cpuModel.id };
  } finally {
    try { if (dir) await rm(dir,{recursive:true,force:true}); } finally { running=false; }
  }
}
