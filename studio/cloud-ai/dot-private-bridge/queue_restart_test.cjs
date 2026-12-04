"use strict";
const fs=require("node:fs"), os=require("node:os"), path=require("node:path");
const assert=require("node:assert/strict"), {randomBytes}=require("node:crypto");
const {Miniflare}=require("miniflare");
const input=fs.readFileSync(process.argv[2]);
const app=randomBytes(32).toString("hex"), worker=randomBytes(32).toString("hex");
const durableObjectsPersist=fs.mkdtempSync(path.join(os.tmpdir(),"forge-private-queue-"));
const cfg={modules:true,scriptPath:path.join(__dirname,"queue.mjs"),compatibilityDate:"2026-01-01",
 durableObjects:{QUEUE:{className:"ForgePrivateQueue",useSQLite:true}},
 durableObjectsPersist,bindings:{EDITOR_TOKEN:app,WORKER_TOKEN:worker},host:"127.0.0.1",port:0};
const call=(mf, route,token, method="GET",body)=>mf.dispatchFetch("http://localhost"+route,
 {method,body,headers:{authorization:"Bearer "+token}});
(async()=>{
 let a=new Miniflare(cfg);
 try{
  const saved=await call(a,"/api/jobs",app,"POST",input);
  assert.equal(saved.status,202);
  const job=await saved.json();
  await a.dispose();
  a=new Miniflare(cfg);
  const pending=await call(a,"/api/jobs/"+job.id,app);
  assert.equal((await pending.json()).status,"queued");
  const claims=await Promise.all([call(a,"/worker/claim",worker,"POST"),
    call(a,"/worker/claim",worker,"POST"),call(a,"/worker/claim",worker,"POST")]);
  assert.deepEqual(claims.map(x=>x.status).sort(),[200,204,204]);
  const claim=await claims.find(x=>x.status===200).json();
  assert.equal(claim.id,job.id);
  console.log(JSON.stringify({durable_restart_preserved_queued_job:true, simultaneous_claims:3, granted:1}));
 } finally {await a.dispose();fs.rmSync(durableObjectsPersist,{recursive:true,force:true});}
})().catch(e=>{console.error(e);process.exitCode=1;});
