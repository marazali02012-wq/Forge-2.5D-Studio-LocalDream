"use strict";
const {Miniflare}=require("miniflare"), fs=require("node:fs"), path=require("node:path");
const {randomBytes}=require("node:crypto");
const assert=require("node:assert/strict");
const input=fs.readFileSync(process.argv[2]), token=randomBytes(32).toString("hex"), worker=randomBytes(32).toString("hex");
const dir=fs.mkdtempSync(path.join(__dirname,".bounded-clock-"));
for(const f of ["queue.mjs","editor.mjs","pilot_auth.mjs"]) fs.copyFileSync(path.join(__dirname,f),path.join(dir,f));
const entry=path.join(dir,"clock.mjs");
fs.writeFileSync(entry,`
import worker,{ForgePrivateQueue} from "./queue.mjs";
export default {fetch(r,e){ if(new URL(r.url).pathname==="/__test") return e.QUEUE.getByName("private-owner-v1").fetch(r); return worker.fetch(r,e); }};
export class ClockQueue extends ForgePrivateQueue {
 now(){return this.testNow??Date.now()}
 async fetch(r){
  if(new URL(r.url).pathname!=="/__test") return super.fetch(r);
  this.testNow=Number(r.headers.get("x-test-time"));
  if(r.method==="POST") await super.alarm();
  return Response.json({keys:[...(await this.ctx.storage.list()).keys()],alarm:await this.ctx.storage.getAlarm()});
 }
}`);
const mf=new Miniflare({modules:true,scriptPath:entry,compatibilityDate:"2026-01-01",durableObjects:{QUEUE:{className:"ClockQueue",useSQLite:true}},
  bindings:{EDITOR_TOKEN:token,WORKER_TOKEN:worker,FORGE_BOUNDED_WAIT:"1"},host:"127.0.0.1",port:0});
const req=(p,method="GET",t=token,body=null,headers={})=>mf.dispatchFetch("http://localhost"+p,{method,body,headers:{authorization:"Bearer "+t,...headers}});
const clock=(n,alarm=false)=>req("/__test",alarm?"POST":"GET",token,null,{"x-test-time":String(n)}).then(r=>r.json());
const submit=(pic=input)=>req("/api/jobs","POST",token,pic);
const claim=()=>req("/worker/claim","POST",worker,null,{"x-forge-capability":"delivery-v2"});
const status=id=>req("/api/jobs/"+id).then(r=>r.json());
(async()=>{
 const now=Date.now();
 await clock(now);
 assert.equal((await submit()).status,503);
 assert.deepEqual((await clock(now)).keys,[]);
 assert.equal((await req("/worker/claim","POST",token)).status,401);
 assert.equal((await req("/worker/claim","POST",worker)).status,426);
 assert.equal((await claim()).status,204);
 await clock(now+15001);
 assert.equal((await submit()).status,503);
 assert.equal((await claim()).status,204);
 const [a,b]=await Promise.all([submit(),submit(Buffer.concat([input,Buffer.of(0)]))]);
 assert.deepEqual([a.status,b.status].sort(),[202,429]);
 const first=await (a.status===202?a:b).json();
 assert.equal((await clock(now+15001)).alarm,now+15001+45000);
 const timed=await clock(now+15001+45000,true);
 const expired=await status(first.id);
 assert.equal(expired.failure,"claim_timeout");
 assert.equal(expired.attempts,0);
 assert.ok(!timed.keys.includes("in:"+first.id));
 assert.equal((await req("/api/jobs/"+first.id+"/model")).status,409);
 assert.equal((await claim()).status,204);
 const fresh=await (await submit()).json();
 const one=await (await claim()).json();
 assert.equal(one.id,fresh.id);
 assert.equal(one.compute_limit,190);
 assert.equal((await clock(now+15001+45000)).alarm,now+15001+45000+280000);
 assert.equal((await claim()).status,204);
 await clock(now+15001+45000+280001,true);
 const lost=await status(fresh.id);
 assert.equal(lost.failure,"result_timeout");
 assert.equal(lost.attempts,1);
 assert.equal((await req("/worker/jobs/"+fresh.id+"/input","GET",worker,null,{"x-forge-lease":one.lease})).status,409);
 console.log(JSON.stringify({offlineRejectNoImage:true,authBeforeHeartbeat:true,lastSeenExpiryMs:15000,oneAdmissionRace:true,queueDeadlineMs:45000,expiredInputRemoved:true,doubleClaimBlocked:true,lostWorkerTerminalNoRequeue:true,oldLeaseRejected:true,clock:"test-only Workerd clock"}));
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{await mf.dispose();fs.rmSync(dir,{recursive:true,force:true})});
