// Public upstream fixture; normal UI only, no login/anti-bot bypass, no retries.
// Anonymous quota shared across Spaces. One generation at most, no product enablement.
import {chromium} from 'playwright';
import {mkdirSync,writeFileSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const out='gpu-ui-result';mkdirSync(out,{recursive:true});
const host='https://vast-ai-triposg.hf.space';
const report={provider:'VAST-AI/TripoSG',anonymous:true,production_enabled:false,actual_3d_verified:false,status:'blocked',attempts:0};
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1280,height:900}});
let capture;let captured=false;let issue='';
page.on('response',async res=>{
  if(!report.attempts||captured||res.status()!==200)return;
  const u=new URL(res.url());
  if(u.origin!==host||!u.pathname.includes('/file=')||!u.pathname.toLowerCase().endsWith('.glb'))return;
  try {
    const length=Number(res.headers()['content-length']);
    if(!Number.isFinite(length)||length<=20||length>30_000_000)return;
    const raw=await res.body();
    if(raw.length!==length||raw.subarray(0,4).toString()!=='glTF'||raw.readUInt32LE(4)!==2||raw.readUInt32LE(8)!==raw.length)return;
    captured=true;capture=raw;
  }catch{}
});
try{
  await page.goto(host,{waitUntil:'domcontentloaded',timeout:45000});
  if(new URL(page.url()).origin!==host)throw Error('unexpected redirect');
  const button=page.getByRole('button',{name:'Generate Shape',exact:true});
  await button.waitFor({state:'visible',timeout:45000});
  // Let Gradio finish its documented demo.load session creation.
  const input=page.locator('input[type=file][accept*="image"]').first();
  await input.waitFor({state:'attached',timeout:15000});
  await input.setInputFiles('gpu-ui-result/source.png');
  const steps=page.getByRole('slider',{name:'Number of inference steps'});
  if(await steps.count()===1){await steps.focus();await steps.press('Home');}
  // No cached example click. Explicitly generate only once from uploaded public fixture.
  await page.screenshot({path:out+'/before.png',fullPage:true});
  report.attempts=1;
  const start=Date.now();
  await button.click({timeout:15000});
  while(Date.now()-start<220000&&!captured){
    const alerts=await page.locator('[role=alert], .error, .toast').allTextContents();
    issue=alerts.find(s=>/quota|zero.?gpu|session not found|error|failed|sign in|log in/i.test(s))||'';
    if(issue)break;
    await page.waitForTimeout(1000);
  }
  report.seconds=(Date.now()-start)/1000;
  if(capture){writeFileSync(out+'/model.glb',capture);report.status='glb_received';report.bytes=capture.length;report.sha256=createHash('sha256').update(capture).digest('hex');}
  else report.reason=issue?issue.slice(0,300):'No actual GLB response within bounded UI attempt';
}catch(e){report.reason=String(e).slice(0,300);}
finally{
  try{await page.screenshot({path:out+'/after.png',fullPage:true,timeout:10000});}catch{}
  writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));await browser.close();
}
