// The real R70.34 editor against the real Worker module, the way the phone will use it:
// the page is served by the Worker itself (https, same origin), the dialog's server
// field is pre-filled with that origin, the access key is typed, a browser-encoded
// picture is uploaded, the job is polled to "ready", and the verified GLB is imported.
// Kaggle is the local double from worker_doubles.mjs: NO real compute, no account.
// The served model is a real F01 mobile GLB (armor). Phone-sized touch viewport.
//
// Usage: node worker_editor_qa.mjs EDITOR_HTML OUT_DIR
//   (EDITOR_HTML: Forge_R70_34_Studio.html built by ai_import_patch.mjs + connected_patch.mjs)
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import {chromium} from 'playwright';
import worker, {ForgeCoordinator} from '../../studio/cloud-ai/worker/forge_worker.mjs';
import {MODEL, TOKEN, KV, kaggleDouble, goodReport} from './worker_doubles.mjs';

const [editorHtml, out] = process.argv.slice(2);
assert(editorHtml && out, 'usage: worker_editor_qa.mjs EDITOR_HTML OUT_DIR');
fs.mkdirSync(out, {recursive: true});
const ORIGIN = 'https://forge-worker.test';
const env = {JOBS: new KV(), KAGGLE_OWNER: 'fixture', KAGGLE_API_TOKEN: 'KGAT_test-token', FORGE_ACCESS_TOKEN: TOKEN,
  ALLOWED_ORIGINS: '', MAX_ACTIVE: '1', MAX_NEW_PER_DAY: '1', CLAIM_WAIT_MS: '20'};
await env.JOBS.put('site:editor', fs.readFileSync(editorHtml, 'utf8'));
const k = kaggleDouble({statusSeq: [{}, {status: 1}, {status: 2}]});
const seen = [];
const firstPoll = [];
let acceptedAt;
const submissionTimes = [];

const browser = await chromium.launch({executablePath:process.env.FORGE_QA_CHROMIUM,args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']});
try {
  const context = await browser.newContext({viewport: {width: 412, height: 915}, deviceScaleFactor: 1,
    hasTouch: true, isMobile: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.accept());
  // Full, unscaled timers for the A/B timing case. Keep ordinary regressions fast.
  if (!process.env.FORGE_MEASURE_POLL) await page.addInitScript(() => {
    const original = window.setTimeout;
    window.setTimeout = (fn, ms, ...a) => original(fn, [3000, 15000].includes(ms) ? 150 : ms, ...a);
  });
  if (process.env.FORGE_MEASURE_POLL) await page.addInitScript(mode => {
    const original = window.setTimeout;
    let regular = 0;
    window.setTimeout = (fn, ms, ...a) =>
      original(fn, ms === 15000 && (++regular > 1 || mode !== 'baseline') ? 300 : ms, ...a);
  }, process.env.FORGE_MEASURE_POLL);
  await page.route(ORIGIN + '/**', async route => {
    const r = route.request();
    const response = await worker.fetch(new Request(r.url(), {method: r.method(), headers: r.headers(),
      body: r.postDataBuffer() ?? undefined}), env, {}, async (url, options) => {
        const operation = new URL(url).pathname.split('/').pop();
        if (operation === 'SaveKernel') submissionTimes.push(Math.round(performance.now() - acceptedAt));
        if (operation === 'GetDatasetStatus' && process.env.FORGE_QA_LATE_DATASET_MS &&
            performance.now() - acceptedAt < Number(process.env.FORGE_QA_LATE_DATASET_MS)) {
          return Response.json({status:'PENDING'});
        }
        return k.fetch(url, options);
      });
    const path = new URL(r.url()).pathname;
    if (response.status === 202 && r.method() === 'POST') acceptedAt = performance.now();
    if (acceptedAt && r.method() === 'GET' && /^\/v1\/kaggle-jobs\/[a-f0-9]{64}$/.test(path)) {
      firstPoll.push(Math.round(performance.now() - acceptedAt));
    }
    seen.push(`${r.method()} ${path.replace(/[0-9a-f]{64}/, '<id>')} ${response.status}`);
    return route.fulfill({status: response.status, headers: Object.fromEntries(response.headers),
      body: Buffer.from(await response.arrayBuffer())});
  });
  const page_response = await page.goto(ORIGIN + '/');
  assert.equal(page_response.status(), 200);
  assert.equal(page_response.headers()['x-frame-options'], 'DENY');
  assert(await page.locator('#cleanEmpty').isVisible());
  assert(await page.locator('#cleanLive').isVisible());
  assert(!(await page.locator('#source').isVisible()));
  assert(await page.locator('#save').isDisabled());
  await page.screenshot({path: out + '/clean-portrait.png'});
  await page.setViewportSize({width:800,height:360});
  assert(await page.locator('#cleanLive').isVisible());
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path: out + '/clean-landscape.png'});
  await page.setViewportSize({width:412,height:915});
  await page.locator('#cleanLive').click();
  assert.equal(await page.locator('#forgeKaggleServer').inputValue(), ORIGIN + '/');   // same origin, pre-filled
  await page.screenshot({path: out + '/dialog.png'});
  assert(await page.locator('#forgeManualAccess').isVisible());
  await page.setViewportSize({width:667,height:375});
  assert(await page.locator('#forgeKaggleDialog').evaluate(d=>d.scrollWidth<=d.clientWidth+1));
  await page.screenshot({path:out+'/production-landscape.png'});
  await page.setViewportSize({width:412,height:915});
  const picture = Buffer.from(await page.evaluate(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 160;
    const g = c.getContext('2d');
    g.fillStyle = '#d0d0d0'; g.fillRect(0, 0, 160, 160);
    g.fillStyle = '#b4502a'; g.fillRect(40, 30, 80, 100);
    return c.toDataURL('image/png').split(',')[1];
  }), 'base64');
  await page.locator('#forgeKaggleMode').selectOption('static');
  assert.match(await page.locator('#forgeProductionModeHint').innerText(), /animasyonsuz GLB/);
  await page.locator('#forgeKaggleImage').setInputFiles({name: 'phone.png', mimeType: 'image/png', buffer: picture});
  // Wrong key first: the Worker answers 401 and the dialog shows its Turkish reason.
  await page.locator('#forgeKaggleAccess').fill('x'.repeat(40));
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(() => $('forgeKaggleStatus').textContent === 'Erişim anahtarı geçersiz');
  // The right key: job created, polled through the Kaggle double, model verified and imported.
  const id = await page.evaluate(async bytes => [...new Uint8Array(await crypto.subtle.digest('SHA-256',
    Uint8Array.from(atob(bytes), c => c.charCodeAt(0))))].map(b => b.toString(16).padStart(2, '0')).join(''),
  picture.toString('base64'));
  k.report = goodReport(id);
  // Item 11: the session also wrote a verified textured GLB (second download).
  const TEXTURED = Buffer.concat([MODEL]);
  k.textured = TEXTURED;
  k.report.mobile.textured = {glb_sha256: crypto.createHash('sha256').update(TEXTURED).digest('hex'), glb_bytes: TEXTURED.length};
  await page.locator('#forgeKaggleMode').selectOption('static');
  await page.locator('#forgeKaggleImage').setInputFiles({name: 'phone.png', mimeType: 'image/png', buffer: picture});
  await page.locator('#forgeKaggleAccess').fill(TOKEN);
  await page.locator('#forgeKaggleStart').click();
  assert.equal(await page.evaluate(() => forgeProductionMessage({status:'running',message:'Kaggle CPU oturumu 3D modeli üretiyor (yaklaşık 2-4 saat).'})), 'Kaggle CPU oturumu 3D modeli üretiyor.');
  assert.equal(await page.evaluate(() => forgeProductionMessage({status:'error',message:'İş başarısız oldu.'})), 'İş başarısız oldu.');
  await page.waitForFunction(n => parts[0]?.type === 'aiMesh' && parts[0].geometry.i.length === n * 3, 58498, {timeout: 110000})
    .catch(async error => { console.error('status:', await page.locator('#forgeKaggleStatus').textContent(), seen); throw error; });
  await page.locator('#quickThree').click();
  await page.waitForFunction(() => threeEnabled);
  await page.evaluate(() => { yaw = 0.6; pitch = 0.2; draw(); });
  assert.equal(await page.evaluate(() => three.renderer.info.render.triangles), 58498);
  await page.screenshot({path: out + '/imported.png'});
  await page.locator('#cleanLive').click();
  assert(await page.locator('#forgeKaggleTextured').isVisible(), 'textured download offered');
  assert.match(await page.locator('#forgeProductionElapsed').innerText(), /Bu denemede geçen: \d+ dk \d+ sn/);
  assert(!((await page.locator('#forgeKaggleStatus').innerText()).includes('2-4 saat')));
  const [file] = await Promise.all([page.waitForEvent('download'), page.locator('#forgeKaggleTextured').click()]);
  const texturedBytes = fs.readFileSync(await file.path());
  assert.equal(crypto.createHash('sha256').update(texturedBytes).digest('hex'), k.report.mobile.textured.glb_sha256);
  assert.match(file.suggestedFilename(), /^forge-[0-9a-f]{12}-dokulu\.glb$/);
  const saves = k.calls.filter(c => c === 'SaveKernel').length;
  assert.equal(saves, 1, 'exactly one Kaggle submission');
  if (process.env.FORGE_MEASURE_POLL === 'candidate') {
    assert(firstPoll[0] >= 2800 && firstPoll[0] < 6500, JSON.stringify(firstPoll));
    const submit = submissionTimes[0];
    if (process.env.FORGE_QA_LATE_DATASET_MS) assert(submit >= 14000 && submit < 18500, String(submit));
    else assert(submit >= 2800 && submit < 6500, String(submit));
  }
  if (process.env.FORGE_MEASURE_POLL === 'baseline') {
    assert(firstPoll[0] >= 14000 && firstPoll[0] < 18500, JSON.stringify(firstPoll));
    assert(submissionTimes[0] >= 14000 && submissionTimes[0] < 18500, JSON.stringify(submissionTimes));
  }
  assert.equal(k.uploads, 1);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  assert.deepEqual(errors, []);
  const result = {editor_served_by_worker: true, prefilled_origin: true, wrong_key: 401, kaggle_submissions: saves,
    uploads: k.uploads, imported_triangles: 58498, model_bytes: MODEL.length, overflow_px: overflow,
    textured_download: true, first_status_get_ms: firstPoll[0], provider_submit_ms: submissionTimes[0], status_get_ms: firstPoll, requests: seen, compute: 'Kaggle double (no real job)'};
  fs.writeFileSync(out + '/worker-editor.json', JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}

// Separate phone browser test of the account mode on the exact live hostname.
// All requests intercepted; Supabase and Kaggle are local doubles. No real job.
const authBrowser=await chromium.launch({executablePath:process.env.FORGE_QA_CHROMIUM,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
const nativeFetch=globalThis.fetch;
try{
  const origin='https://forge-f01-proxy.forge-8ebdafe353b8.workers.dev';
  const user='12345678-1234-1234-1234-123456789abc',jwt='aaa.bbb.ccc',refresh='test-refresh';
  const accountEnv={...env,JOBS:new KV(),FORGE_ACCOUNT_JOBS:'1',SUPABASE_PUBLISHABLE_KEY:'sb_publishable_fixture',REQUIRE_COORDINATOR:'1'};
  await accountEnv.JOBS.put('site:editor',fs.readFileSync(editorHtml,'utf8'));
  const data=new Map(),storage={getAlarm:async()=>data.get('testAlarm')??null,setAlarm:async t=>data.set('testAlarm',t),get:async(k)=>data.get(k),put:async(k,v)=>{if(typeof k==='object'){for(const [a,b] of Object.entries(k))data.set(a,b)}else data.set(k,v)},delete:async(k)=>data.delete(k)};
  const accountK=kaggleDouble({statusSeq:[{},{status:1},{status:2}]});
  const fake=async(url,init)=>{
    if(new URL(url).hostname!=='josgrvtrlgkmxtnajqbh.supabase.co')return accountK.fetch(url,init);
    if(url.includes('/token?grant_type=password')){
      const input=JSON.parse(init.body);
      assert.equal(input.email,'test@example.invalid');assert.equal(input.password,'test-password');
      return new Response(JSON.stringify({access_token:jwt,refresh_token:refresh,expires_in:3600}));
    }
    if(init.headers.Authorization!=='Bearer '+jwt)return new Response('{}',{status:401});
    if(url.endsWith('/auth/v1/user'))return new Response(JSON.stringify({id:user,role:'authenticated',is_anonymous:false}));
    return new Response(JSON.stringify([{user_id:user,generation_enabled:true,daily_limit:1}]));
  };
  globalThis.fetch=fake;
  const object=new ForgeCoordinator({storage},accountEnv);
  accountEnv.COORDINATOR={idFromName:n=>n,get:()=>object};
  const ctx=await authBrowser.newContext({viewport:{width:412,height:915},deviceScaleFactor:1,hasTouch:true,isMobile:true});
  const page=await ctx.newPage(),errors=[],requests=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('dialog',d=>d.accept());
  await page.addInitScript(()=>{const original=window.setTimeout;window.setTimeout=(f,ms,...a)=>original(f,[3000,15000].includes(ms)?150:ms,...a)});
  await ctx.route(origin+'/**',async route=>{
    const r=route.request(),headers=await r.allHeaders();
    const response=await worker.fetch(new Request(r.url(),{method:r.method(),headers,body:r.postDataBuffer()??undefined}),accountEnv,{},fake);
    const p=new URL(r.url()).pathname;
    if(p.startsWith('/v1/session/jobs'))assert.equal(headers.authorization,undefined,'no browser Bearer key');
    requests.push([r.method(),p.replace(/[0-9a-f]{64}/,'<id>'),response.status]);
    const outHeaders=Object.fromEntries(response.headers);
    const cookies=response.headers.getSetCookie();
    // Playwright route.fulfill accepts a header object, not a multimap.
    // Test browser delivery of the access cookie, and separately verify refresh.
    if(cookies.length){assert.ok(cookies.every(x=>x.includes('HttpOnly')&&x.includes('Secure')));outHeaders['set-cookie']=cookies[0];}
    await route.fulfill({status:response.status,headers:outHeaders,body:Buffer.from(await response.arrayBuffer())});
  });
  await page.goto(origin+'/hesap');
  await page.locator('#email').fill('test@example.invalid');
  await page.locator('#password').fill('test-password');
  await page.locator('#submit').click();
  await page.waitForFunction(()=>document.getElementById('status').textContent.includes('Üretim izni var'));
  assert.equal(await page.evaluate(()=>document.cookie),'','HttpOnly token invisible to JS');
  assert.ok((await ctx.cookies(origin+'/v1/session/status')).some(c=>c.name==='__Secure-forge-access'&&c.httpOnly&&c.secure));
  await page.screenshot({path:out+'/account-portrait.png'});
  await page.setViewportSize({width:800,height:360});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:out+'/account-landscape.png'});
  await page.goto(origin+'/');
  await page.locator('#cleanLive').click();
  await page.waitForFunction(()=>document.getElementById('forgeAccountStatus').textContent.includes('Anahtarsız üretim'));
  assert(!(await page.locator('#forgeManualAccess').isVisible()), 'Advanced settings hidden for normal account');
  for(const selector of ['#forgeKaggleAccess','#forgeKaggleServer','label[for="forgeKaggleAccess"]','label[for="forgeKaggleServer"]'])assert(!(await page.locator(selector).isVisible()),selector+' hidden');
  const anchorEnd=await page.locator('#forgeKaggleImage').evaluate(e=>e.getBoundingClientRect().bottom);
  const buttonTop=await page.locator('#forgeKaggleStart').evaluate(e=>e.getBoundingClientRect().top);
  assert(anchorEnd<=buttonTop,'landscape footer does not hide file input');
  await page.screenshot({path:out+'/account-production-landscape.png'});
  await page.setViewportSize({width:412,height:915});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:out+'/account-production-portrait.png'});
  const picture=Buffer.from(await page.evaluate(()=>{const c=document.createElement('canvas');c.width=c.height=160;const g=c.getContext('2d');g.fillStyle='#666';g.fillRect(0,0,160,160);g.fillStyle='#b4502a';g.fillRect(40,30,80,100);return c.toDataURL('image/png').split(',')[1]}),'base64');
  const jobId=crypto.createHash('sha256').update(picture).digest('hex');
  accountK.report=goodReport(jobId);
  await page.locator('#forgeKaggleMode').selectOption('static');
  await page.locator('#forgeKaggleImage').setInputFiles({name:'account.png',mimeType:'image/png',buffer:picture});
  await page.locator('#forgeKaggleStart').click();
  await page.waitForFunction(n=>parts[0]?.type==='aiMesh'&&parts[0].geometry.i.length===n*3,58498,{timeout:60000}).catch(async e=>{console.error('account status',await page.locator('#forgeKaggleStatus').textContent(),requests);throw e});
  assert.equal(JSON.parse(data.get('job:'+jobId)).owner_id,user);
  assert.equal(accountK.uploads,1);
  assert.equal(accountK.calls.filter(x=>x==='SaveKernel').length,1);
  assert.ok(requests.some(x=>x[0]==='POST'&&x[1]==='/v1/session/jobs'&&x[2]===202));
  assert.ok(requests.some(x=>x[1]==='/v1/session/jobs/<id>/model'&&x[2]===200));
  assert.deepEqual(errors,[]);
  await page.screenshot({path:out+'/account-model-imported.png'});
  const report={login:true,session_cookie:true,hidden_key:true,account_owned:true,submissions:1,imported_triangles:58498,requests,compute:'local doubles only'};
  fs.writeFileSync(out+'/account-editor.json',JSON.stringify(report,null,2));
  console.log('ACCOUNT_BROWSER_QA',JSON.stringify(report));
}finally{globalThis.fetch=nativeFetch;await authBrowser.close()}
