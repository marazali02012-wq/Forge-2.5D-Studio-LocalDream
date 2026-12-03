import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker from '../../studio/cloud-ai/worker/forge_worker.mjs';
import {characterMatches,TRIPOSR_REVISION,CLIPS} from '../../studio/cloud-ai/worker/animated_kernel.mjs';
import {sha,TOKEN,KV,kaggleDouble,goodReport} from './worker_doubles.mjs';

const path=process.argv[2];
if(!path) throw new Error('Pass a real, validated animated TripoSR GLB (not committed by this test).');
const model=fs.readFileSync(path);
const j=JSON.parse(model.subarray(20,20+model.readUInt32LE(12)));
const positions=new Set();let triangles=0;
for(const m of j.meshes) for(const p of m.primitives){positions.add(p.attributes.POSITION);triangles+=j.accessors[p.indices].count/3;}
const vertices=[...positions].reduce((s,i)=>s+j.accessors[i].count,0);
const input=sha('local latency regression fixture'),id=sha('forge:animated:v1:'+input);
const fileHash=sha(model);
const mobile={...goodReport(id,model).mobile,vertices,triangles,joints:26,clips:CLIPS,profile:'animated',khronos:{errors:0,warnings:0}};
assert.ok(characterMatches(model.buffer.slice(model.byteOffset,model.byteOffset+model.byteLength),mobile));
const timings={wait:1,setup:1,inference:1,mesh:1,rig:1,validation:1,total_to_kernel_output:6}; // fixture provider clock, not inference evidence

async function run({enabled=true,coordinated=true,late=false,corrupt=false}={}){
 const k=kaggleDouble({statusSeq:[{status:2}]});
 k.model=model;
 k.report={...goodReport(id,model),original_sha256:input,engine:'TripoSR',model_revision:TRIPOSR_REVISION,timings,
           generation_seconds:3,session_seconds:5,mobile:corrupt?{...mobile,glb_sha256:'0'.repeat(64)}:mobile};
 const env={JOBS:new KV(),KAGGLE_OWNER:'fixture',KAGGLE_API_TOKEN:'KGAT_test-token',FORGE_ACCESS_TOKEN:TOKEN,
            COORDINATED:coordinated,FAST_ANIMATED_DELIVERY:enabled?'1':'0'};
 env.JOBS.batch=async values=>{for(const [k,v] of Object.entries(values))await env.JOBS.put(k,v);};
 const created=new Date().toISOString();
 await env.JOBS.put('active',JSON.stringify([id]));
 await env.JOBS.put('job:'+id,JSON.stringify({id,state:'submitted',mode:'animated',source_sha256:input,inference_id:id,slug:'latency-test',dataset:'latency-test',created,updated:created}));
 let missing=late, outputLists=0;
 const transport=async (url,opts)=>{
   if(url.endsWith('ListKernelSessionOutput')){
      outputLists++;
      if(missing){missing=false;return new Response(JSON.stringify({files:[]}));}
   }
   return k.fetch(url,opts);
 };
 const get=(suffix='')=>worker.fetch(new Request('https://worker.example/v1/jobs/'+id+suffix,{headers:{Authorization:'Bearer '+TOKEN}}),env,{},transport);
 const firstResponse=await get(),first=await firstResponse.json();
 if(corrupt){
   assert.equal(firstResponse.status,502);
   assert.equal((await env.JOBS.get('job:'+id,'json')).state,'verifying');
   assert.equal((await get('/model')).status,409);
   return {first:firstResponse.status,servable:false,outputLists};
 }
 assert.equal(firstResponse.status,200);
 const polls=(enabled&&coordinated&&!late)?1:2;
 if(polls===2){
   assert.equal(first.state,'verifying');
   assert.equal((await get('/model')).status,409);
 }
 const final=polls===1?first:await (await get()).json();
 assert.equal(final.state,'ready');
 const exported=await get('/model');
 assert.equal(exported.status,200);
 const delivered=Buffer.from(await exported.arrayBuffer());
 assert.equal(sha(delivered),fileHash);
 if(enabled&&coordinated&&!late&&process.env.FORGE_REPLAY_GLB)fs.writeFileSync(process.env.FORGE_REPLAY_GLB,delivered);
 assert.deepEqual(await env.JOBS.get('active','json'),[]);
 assert.ok(!k.calls.includes('SaveKernel')); // never start/resubmit a model
 return {first:first.state,polls,outputLists,sha256:fileHash};
}
const legacy=await run({enabled:false}),nonCoordinator=await run({coordinated:false}),samePoll=await run(),late=await run({late:true}),corrupt=await run({corrupt:true});
assert.equal(legacy.polls,2);assert.equal(nonCoordinator.polls,2);assert.equal(samePoll.polls,1);assert.equal(late.outputLists,2);assert.equal(corrupt.servable,false);
console.log(JSON.stringify({tests:5,model:{vertices,triangles,bytes:model.length,sha256:fileHash},legacy,nonCoordinator,samePoll,late,corrupt},null,2));
