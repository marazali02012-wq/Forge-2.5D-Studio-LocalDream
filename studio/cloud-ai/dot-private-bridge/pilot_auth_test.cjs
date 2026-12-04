"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {randomBytes,createHash,createHmac}=require("node:crypto");
const {Miniflare}=require("miniflare");
const [image,glb]=process.argv.slice(2).map(p=>fs.readFileSync(p));
const app=randomBytes(32).toString("hex"), worker=randomBytes(32).toString("hex"), secret=randomBytes(32).toString("hex");
const host="https://forge-pilot.qa.example";
const mf=new Miniflare({modules:true,scriptPath:path.join(__dirname,"queue.mjs"),compatibilityDate:"2026-01-01",
 durableObjects:{QUEUE:{className:"ForgePrivateQueue",useSQLite:true}},
 bindings:{FORGE_AUTH_MODE:"private-pilot",FORGE_PILOT_HOST:"forge-pilot.qa.example",EDITOR_TOKEN:app,WORKER_TOKEN:worker,FORGE_PILOT_SESSION_SECRET:secret}});
const call=(p,method="GET",headers={},body)=>mf.dispatchFetch(host+p,{method,headers,body});
(async()=>{
 try{
  const page=await call("/");
  assert.match(await page.text(),/Özel test girişi/);
  for(const hostname of ["https://other.qa.example","http://forge-pilot.qa.example","http://localhost"]){
    assert.equal((await mf.dispatchFetch(hostname)).status,503);
  }
  assert.equal((await call("/session","POST",{origin:"https://unrelated.example"},app)).status,403);
  assert.equal((await call("/session","POST",{origin:host},worker)).status,401);
  const login=await call("/session","POST",{origin:host},app);
  assert.equal(login.status,204);
  const set=login.headers.get("set-cookie");
  assert.match(set,/^__Host-forge-pilot=.*; Path=\/; HttpOnly; Secure; SameSite=Strict; Max-Age=1200$/);
  const cookie=set.split(";")[0];
  const editor=await call("/","GET",{cookie});
  assert.match(await editor.text(),/const embeddedAuth = true/);
  const bad=cookie.slice(0,-1)+(cookie.endsWith("0")?"1":"0");
  assert.equal((await call("/api/jobs","POST",{origin:host,cookie:bad},image)).status,401);
  const exp=String(Math.floor(Date.now()/1000)-1);
  const claim=randomBytes(16).toString("hex")+"."+exp;
  const expired="__Host-forge-pilot="+claim+"."+createHmac("sha256",secret).update(claim).digest("hex");
  assert.equal((await call("/api/jobs","POST",{origin:host,cookie:expired},image)).status,401);
  assert.equal((await call("/api/jobs","POST",{origin:host,cookie:cookie+"; "+cookie},image)).status,401);
  assert.equal((await call("/api/jobs","POST",{origin:host,authorization:"Bearer "+app},image)).status,401);
  assert.equal((await call("/api/jobs","POST",{cookie},image)).status,403);
  const saved=await call("/api/jobs","POST",{origin:host,cookie},image);
  assert.equal(saved.status,202);
  const job=await saved.json();
  assert.equal((await call("/api/jobs/"+job.id+"/model","GET")).status,401);
  assert.equal((await call("/worker/claim","POST",{cookie})).status,401);
  const w=await (await call("/worker/claim","POST",{authorization:"Bearer "+worker})).json();
  assert.equal(w.id,job.id);
  const digest=createHash("sha256").update(glb).digest("hex");
  // Use the reference real CPU GLB to exercise only the alternate HTTPS/auth flow.
  const completed=await call("/worker/jobs/"+w.id+"/result","POST",{
    authorization:"Bearer "+worker,"x-forge-lease":w.lease,"x-sha256":digest,"x-forge-device":"cpu"},glb);
  assert.equal(completed.status,200);
  const returned=await call("/api/jobs/"+job.id+"/model","GET",{cookie});
  assert.equal(returned.headers.get("x-sha256"),digest);
  assert.deepEqual(Buffer.from(await returned.arrayBuffer()),glb);
  const logout=await call("/session/end","POST",{cookie,origin:host});
  assert.equal(logout.status,204);
  assert.match(logout.headers.get("set-cookie"),/Max-Age=0/);
  console.log(JSON.stringify({simulated_private_https_host:true,live_deployment:false,https_origin_gate:true,
    public_surface_login_only:true,cookie_http_only_secure_strict:true,bad_origin_rejected:true,
    invalid_signed_expired_duplicate_cookie_rejected:true,token_scopes_separate:true,
    authenticated_result_sha256:digest,logout_cookie_cleared:true,existing_real_cpu_glb_fixture_used:true}));
 } finally {await mf.dispose();}
})().catch(e=>{console.error(e);process.exitCode=1;});
