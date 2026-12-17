import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { cloudflareQAProvider } from './cloudflare-qa.mjs';

const model = 'flux-2-klein-4b';
const params = { model, width:512, height:768, prompt:'Buz muhafızı' };
const data = Buffer.from('synthetic-png-data');
const success = () => Response.json({success:true, result:{image:data.toString('base64')}});
async function setup(t, overrides = {}) {
  const dir = await mkdtemp(join(tmpdir(),'cfqa-'));
  t.after(() => rm(dir,{recursive:true,force:true}));
  let time = new Date('2026-01-09T12:00:00Z').valueOf();
  const env = {
    FORGE_CF_QA_ENABLE:'1', FORGE_CF_WORKERS_PLAN:'free', FORGE_CF_FREE_VERIFIED_DATE:'2026-01-09',
    FORGE_CF_FREE_NEURONS_LEFT:'300', FORGE_CF_QA_LEDGER_DIR:dir, CLOUDFLARE_ACCOUNT_ID:'a'.repeat(32),
    CLOUDFLARE_API_TOKEN:'test-token-synthetic', ...overrides
  };
  const calls = [];
  const opts = {localOnly:true, now:()=>time, inspectImage:()=>({width:512,height:768,mime:'image/png'}),
    fetchImpl:async (...args) => {calls.push(args); return success();}};
  return { env, opts, calls, dayChange:()=>{time+=86400000;} };
}
test('off by default and without verified-loopback assertion',async t=>{
  const {env,opts,calls} = await setup(t);
  for (const p of [cloudflareQAProvider({}, opts),cloudflareQAProvider(env,{...opts,localOnly:false})]) {
    assert.equal(p.available,false);
    assert.equal(p.verifiedFree,false);
    assert.equal(p.models[0].verifiedFree,false);
    await assert.rejects(p.generate(params));
  }
  assert.equal(calls.length,0);
});
test('strict portrait/model gate rejects before outbound and successful POST reserves one persistent daily attempt',async t=>{
  const {env,opts,calls} = await setup(t);
  const p = cloudflareQAProvider(env,opts);
  assert.equal(p.available,true);
  for (const override of [{width:768},{seed:1},{reference:'x'},{model:'other'}])
    await assert.rejects(p.generate({...params,...override}),{status:400});
  assert.equal(calls.length,0);
  const output = await p.generate(params);
  assert.deepEqual(output,{bytes:data,mime:'image/png'});
  assert.equal(calls.length,1);
  const [url, options] = calls[0];
  assert.equal(String(url),`https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-2-klein-4b`);
  assert.equal(options.redirect,'error');
  assert.deepEqual([...options.body], [['prompt',params.prompt],['width','512'],['height','768']]);
  const afterRestart = cloudflareQAProvider(env,opts);
  assert.equal(afterRestart.available,false);
  await assert.rejects(afterRestart.generate(params));
  assert.equal(calls.length,1);
});
test('stale date, paid plan and insufficient quota result in zero requests',async t=>{
  const {env,opts,dayChange,calls} = await setup(t);
  for (const override of [{FORGE_CF_WORKERS_PLAN:'paid'},{FORGE_CF_FREE_NEURONS_LEFT:'59'}]){
    const p=cloudflareQAProvider({...env,...override},opts);
    await assert.rejects(p.generate(params));
  }
  dayChange();
  const p=cloudflareQAProvider(env,opts);
  assert.equal(p.available,false);
  await assert.rejects(p.generate(params));
  assert.equal(calls.length,0);
});
for(const status of [401,403,429,502]) test(`upstream ${status} fails without redirect, leaks, parsing or retry`,async t=>{
  const {env,opts} = await setup(t);
  let calls=0;
  opts.fetchImpl = async () => {calls++; return new Response('upstream-secret',{status});};
  const p=cloudflareQAProvider(env,opts);
  await assert.rejects(p.generate(params),err=>err.status===status&&!err.message.includes('upstream-secret'));
  await assert.rejects(p.generate(params));
  assert.equal(calls,1);
});
test('malformed, short-sized image cannot pass',async t=>{
  const {env,opts} = await setup(t);
  opts.inspectImage=()=>({width:384,height:512,mime:'image/png'});
  await assert.rejects(cloudflareQAProvider(env,opts).generate(params),{status:502});
});
test('oversized streamed response is canceled without reading to completion',async t=>{
  const {env,opts} = await setup(t);
  let canceled=false;
  opts.fetchImpl=async()=>new Response(new ReadableStream({
    pull(ctrl){ctrl.enqueue(new Uint8Array(1024*1024));},
    cancel(){canceled=true;}
  }),{headers:{'Content-Type':'application/json'}});
  await assert.rejects(cloudflareQAProvider(env,opts).generate(params),{status:502});
  assert.equal(canceled,true);
});
test('two provider instances sharing the ledger cannot both send',async t=>{
  const {env,opts,calls} = await setup(t);
  const one=cloudflareQAProvider(env,opts), two=cloudflareQAProvider(env,opts);
  assert.equal(one.available,true);
  assert.equal(two.available,true);
  const results=await Promise.allSettled([one.generate(params),two.generate(params)]);
  assert.deepEqual(results.map(x=>x.status),['fulfilled','rejected']);
  assert.equal(calls.length,1);
});
test('network throw never leaks upstream error and reserves without retry',async t=>{
  const {env,opts} = await setup(t);
  let calls=0;
  opts.fetchImpl=async()=>{calls++;throw Error('never-propagate-token');};
  await assert.rejects(cloudflareQAProvider(env,opts).generate(params),err=>err.status===502&&!err.message.includes('never-propagate-token'));
  await assert.rejects(cloudflareQAProvider(env,opts).generate(params));
  assert.equal(calls,1);
});
