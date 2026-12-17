// Build/test machine browser only. Fake pixels, no real Android/AI verification.
const assert=require('node:assert/strict'), fs=require('node:fs/promises');
const {once}=require('node:events');
const {chromium}=require('playwright');
(async()=>{
  const {createCompanion}=await import('./companion.mjs');
  const {createLocalDream}=await import('./localdream.mjs');
  let tokenCount=78, dispatch=0;
  const adapter=createLocalDream(async(url,opts)=>{
    if(url.endsWith('/tokenize'))return Response.json({count:tokenCount,max_length:77});
    dispatch++;const {width,height,seed}=JSON.parse(opts.body);
    assert.equal(seed,83511);
    const payload={type:'complete',channels:3,width,height,seed,image:Buffer.alloc(width*height*3,128).toString('base64')};
    return new Response('event: complete\ndata: '+JSON.stringify(payload)+'\n\n',{headers:{'Content-Type':'text/event-stream'}});
  });
  const {server,key}=createCompanion(adapter);
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const browser=await chromium.launch({executablePath:process.env.FORGE_CHROMIUM || undefined});
  try{
    const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
    page.setDefaultTimeout(7000);
    const errors=[];page.on('pageerror',e=>errors.push(String(e)));
    await page.goto('http://127.0.0.1:'+server.address().port+'/#'+key);
    assert.ok(!page.url().includes(key));
    await page.locator('#sample').tap();
    assert.match(await page.locator('#prompt').inputValue(),/Original fantasy poison alchemist/);
    await page.locator('#size').selectOption('512x768');
    await page.locator('#render').tap();
    await page.getByText('Komut sınırı aşıldı.',{exact:false}).waitFor();
    assert.equal(dispatch,0);
    tokenCount=52;
    await page.locator('#render').tap();
    await page.getByText('Yerel çıktı geldi.',{exact:false}).waitFor();
    assert.equal(dispatch,1);
    assert.match(await page.locator('#meta').innerText(),/512 × 768.*83511/);
    await page.locator('#card-fit summary').click();
    assert.deepEqual(await page.locator('#mini').evaluate(v=>[v.clientWidth,v.clientHeight,getComputedStyle(v).objectFit]),[96,144,'contain']);
    let done=page.waitForEvent('download');
    await page.locator('#save').click();
    assert.equal((await fs.readFile(await (await done).path())).subarray(0,8).toString('hex'),'89504e470d0a1a0a');
    done=page.waitForEvent('download');
    await page.locator('#save-webp').click();
    assert.equal((await fs.readFile(await (await done).path())).subarray(8,12).toString(),'WEBP');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
    assert.deepEqual(errors,[]);
    console.log('390px Chromium fixture: 78-token blocked; 512x768 decoded; seed 83511 transmitted; sample and 96×144 preview; PNG and WebP correct signatures; no horizontal overflow; no JS errors. Not Android/real generation.');
  }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exit(1);});
