import assert from 'node:assert/strict';
import worker from '../../studio/cloud-ai/worker/forge_worker.mjs';
import {MODEL,sha,TOKEN,KV,kaggleDouble,goodReport} from './worker_doubles.mjs';
const model=MODEL,id=sha('static poll fixture'),fileHash=sha(model);
const mobile=goodReport(id,model).mobile;
async function run({enabled=true,coordinated=true,late=false,corrupt=false}={}){
 const k=kaggleDouble({statusSeq:[{status:2}]});
 k.model=model;
 k.report={...goodReport(id,model),original_sha256:id,mobile:corrupt?{...mobile,glb_sha256:'0'.repeat(64)}:mobile};
 const env={JOBS:new KV(),KAGGLE_OWNER:'fixture',KAGGLE_API_TOKEN:'KGAT_test-token',FORGE_ACCESS_TOKEN:TOKEN,
            COORDINATED:coordinated,FAST_STATIC_DELIVERY:enabled?'1':'0'};
 env.JOBS.batch=async values=>{for(const [k,v] of Object.entries(values))await env.JOBS.put(k,v);};
 const created=new Date().toISOString();
 await env.JOBS.put('active',JSON.stringify([id]));
 await env.JOBS.put('job:'+id,JSON.stringify({id,state:'submitted',mode:'static',slug:'latency-test',dataset:'latency-test',created,updated:created}));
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
 assert.deepEqual(await env.JOBS.get('active','json'),[]);
 assert.ok(!k.calls.includes('SaveKernel')); // never start/resubmit a model
 return {first:first.state,polls,outputLists,sha256:fileHash};
}
const old=await run({enabled:false}),noCoordinator=await run({coordinated:false}),fast=await run(),late=await run({late:true}),bad=await run({corrupt:true});
assert.equal(old.polls,2);assert.equal(noCoordinator.polls,2);
assert.equal(fast.polls,1);assert.equal(late.outputLists,2);assert.equal(bad.servable,false);
console.log(JSON.stringify({tests:5,old,noCoordinator,fast,late,bad,physics:'local provider double; no computation'},null,2));
