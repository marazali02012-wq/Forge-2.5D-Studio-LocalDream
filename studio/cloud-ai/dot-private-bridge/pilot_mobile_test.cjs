"use strict";
// Local test only: Playwright intercepts the synthetic HTTPS host into Workerd.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {randomBytes}=require("node:crypto");
const {Miniflare}=require("miniflare"),{chromium}=require("playwright");
const [exe,out]=process.argv.slice(2).map(x=>path.resolve(x));
const host="https://forge-pilot.qa.example";
const editor=randomBytes(32).toString("hex");
const mf=new Miniflare({modules:true,scriptPath:path.join(__dirname,"queue.mjs"),compatibilityDate:"2026-01-01",
 durableObjects:{QUEUE:{className:"ForgePrivateQueue",useSQLite:true}},
 bindings:{FORGE_AUTH_MODE:"private-pilot",FORGE_PILOT_HOST:new URL(host).hostname,EDITOR_TOKEN:editor,
   WORKER_TOKEN:randomBytes(32).toString("hex"),FORGE_PILOT_SESSION_SECRET:randomBytes(32).toString("hex")}});
let browser;
(async()=>{
 try{
  fs.mkdirSync(out);
  browser=await chromium.launch({executablePath:exe,args:["--no-sandbox"]});
  const page=await browser.newPage({viewport:{width:390,height:740}});
  await page.route("**/*",async route=>{
    const req=route.request();
    if(!req.url().startsWith(host+"/"))return route.abort();
    const body=req.postDataBuffer();
    const source=await mf.dispatchFetch(req.url(),{method:req.method(),headers:await req.allHeaders(),...(body?{body}:{})});
    await route.fulfill({status:source.status,headers:Object.fromEntries(source.headers),body:Buffer.from(await source.arrayBuffer())});
  });
  await page.goto(host+"/");
  await page.getByRole("heading",{name:"Özel test girişi"}).waitFor();
  await page.screenshot({path:path.join(out,"01-giris.png"),fullPage:true});
  await page.getByLabel("Test anahtarı").fill("gecersiz");
  await page.getByRole("button",{name:"Giriş yap",exact:true}).click();
  await page.getByText("Giriş reddedildi.",{exact:true}).waitFor();
  await page.getByLabel("Test anahtarı").fill(editor);
  await page.getByRole("button",{name:"Giriş yap",exact:true}).click();
  await page.getByRole("button",{name:"Üret",exact:true}).waitFor();
  assert.ok(!await page.getByLabel("Özel test anahtarı").isVisible());
  await page.screenshot({path:path.join(out,"02-ozel-ekran.png"),fullPage:true});
  await page.getByRole("button",{name:"Çıkış yap",exact:true}).click();
  await page.getByRole("heading",{name:"Özel test girişi"}).waitFor();
  const res={test_only:true,physical_android:false,unauthenticated_login_only:true,invalid_key_rejected:true,
    valid_key_opens_editor:true,secret_not_in_editor:true,logout_returns_to_login:true,viewport:"390x740"};
  fs.writeFileSync(path.join(out,"mobile.json"),JSON.stringify(res,null,2)+"\n");
  console.log(JSON.stringify(res));
 }finally{if(browser)await browser.close();await mf.dispose();}
})().catch(e=>{console.error(e);process.exitCode=1;});
