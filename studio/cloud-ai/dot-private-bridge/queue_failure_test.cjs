"use strict";
// Crash/expiry exercise against actual Workerd storage with a test-only clock.
const { Miniflare } = require("miniflare");
const fs = require("node:fs"), path = require("node:path");
const { randomBytes } = require("node:crypto");
const assert = require("node:assert/strict");
const input = fs.readFileSync(process.argv[2]);
const file = fs.mkdtempSync(path.join(__dirname, ".forge-clock-"));
const token = randomBytes(40).toString("hex"), worker = randomBytes(40).toString("hex");
fs.copyFileSync(path.join(__dirname,"queue.mjs"),path.join(file,"queue.mjs"));
fs.copyFileSync(path.join(__dirname,"editor.mjs"),path.join(file,"editor.mjs"));
fs.copyFileSync(path.join(__dirname,"pilot_auth.mjs"),path.join(file,"pilot_auth.mjs"));
const entry = path.join(file, "test-only.mjs");
fs.writeFileSync(entry,`
import worker, {ForgePrivateQueue} from "./queue.mjs";
export default {fetch(r,e) {
  if (new URL(r.url).pathname === "/__test") return e.QUEUE.getByName("private-owner-v1").fetch(r);
  return worker.fetch(r,e);
}};
export class TestQueue extends ForgePrivateQueue {
  now() { return this.clock ?? Date.now(); }
  async fetch(r) {
    if (new URL(r.url).pathname === "/__test") {
      this.clock = Number(r.headers.get("x-clock")) || Date.now();
      if (r.method === "POST") await super.alarm();
      return Response.json({time:this.clock,alarm:await this.ctx.storage.getAlarm(),all:[...(await this.ctx.storage.list()).keys()]});
    }
    return super.fetch(r);
  }
}`);
const mf = new Miniflare({ modules:true, scriptPath:entry, compatibilityDate:"2026-01-01",
  durableObjects:{QUEUE:{className:"TestQueue",useSQLite:true}},bindings:{EDITOR_TOKEN:token,WORKER_TOKEN:worker},
  host:"127.0.0.1",port:0});
const call = (p, t, method="GET", body=null, extra={}) =>
  mf.dispatchFetch("http://localhost"+p,{method,body,headers:{authorization:"Bearer "+t,...extra}});
const clock = async (n, alarm=false) => (await call("/__test","fixture",alarm?"POST":"GET",null,{"x-clock":String(n)})).json();
const state = async id => (await call("/api/jobs/"+id,token)).json();
(async()=>{
  try {
    const {time} = await clock(0);
    const first = await (await call("/api/jobs",token,"POST",input)).json();
    for (let i=1;i<6;i++) {
      assert.equal((await call("/api/jobs",token,"POST",Buffer.concat([input,Buffer.from([i])]))).status,202);
    }
    assert.equal((await call("/api/jobs",token,"POST",Buffer.concat([input,Buffer.from([7])]))).status,429);
    assert.equal((await (await call("/api/jobs",token,"POST",input)).json()).id,first.id);
    const c1=await (await call("/worker/claim",worker,"POST")).json();
    // Sorted same-clock keys can pick any current job; validate the actual lease.
    assert.ok(c1.id);
    const s1=await clock(time);
    assert.equal(s1.alarm,time+360000);
    const stale={"x-forge-lease":c1.lease};
    await clock(time+360001,true);
    const queued=await state(c1.id);
    assert.equal(queued.status,"queued");
    assert.equal(queued.attempts,1);
    assert.equal((await call("/worker/jobs/"+c1.id+"/input",worker,"GET",null,stale)).status,409);
    assert.equal((await call("/worker/jobs/"+c1.id+"/result",worker,"POST",Buffer.alloc(30),stale)).status,409);
    const c2=await (await call("/worker/claim",worker,"POST")).json();
    assert.equal(c2.id,c1.id);
    assert.notEqual(c2.lease,c1.lease);
    assert.equal((await call("/worker/jobs/"+c1.id+"/fail",worker,"POST",Buffer.alloc(0),stale)).status,409);
    const end=await clock(time+720002,true);
    const failed=await state(c1.id);
    assert.equal(failed.status,"failed");
    assert.equal(failed.failure,"worker_lost");
    assert.equal(failed.attempts,2);
    assert.ok(!end.all.includes("in:"+c1.id));
    // A terminal result no longer fills one of the six active slots.
    const next=await call("/api/jobs",token,"POST",Buffer.concat([input,Buffer.from([7])]));
    assert.equal(next.status,202);
    const nextId=(await next.json()).id;
    assert.equal((await call("/api/jobs/"+nextId,token,"DELETE")).status,409);
    assert.equal((await call("/api/jobs/"+c1.id,worker,"DELETE")).status,401);
    assert.equal((await call("/api/jobs/"+c1.id,token,"DELETE")).status,204);
    assert.equal((await call("/api/jobs/"+c1.id,token)).status,404);
    const purge=await clock(time+86400001+720002,true);
    assert.equal((await call("/api/jobs/"+c1.id,token)).status,404);
    assert.deepEqual(purge.all,[]);
    assert.equal(purge.alarm,null);
    // Retained records are bounded separately, without silently dropping any.
    for (let i=0;i<48;i++) {
      const fixture=Buffer.concat([input.subarray(0,8),Buffer.from([i])]);
      const x=await call("/api/jobs",token,"POST",fixture);
      assert.equal(x.status,202);
      const j=await x.json();
      const c=await (await call("/worker/claim",worker,"POST")).json();
      assert.equal(c.id,j.id);
      assert.equal((await call("/worker/jobs/"+c.id+"/fail",worker,"POST",null,{"x-forge-lease":c.lease})).status,200);
    }
    assert.equal((await call("/api/jobs",token,"POST",input)).status,429);
    console.log(JSON.stringify({active_capacity:6,seventh:429,retained_cap:48,terminal_frees_active_slot:true,
      explicit_delete_only_terminal:true,duplicate_retained_at_capacity:true,
      alarm_scheduled_at_lease_end:true,offline_lease_requeued:true,old_lease_blocked:true,
      two_attempts_terminal:true,expired_images_removed:true,expired_jobs_removed:true,
      time_advanced_in_workerd_test_only:true}));
  } finally {await mf.dispose();fs.rmSync(file,{recursive:true,force:true});}
})().catch(e=>{console.error(e);process.exitCode=1;});
