// Synthetic pixels only: the browser verifies controls and byte-preserving export.
const assert=require('node:assert/strict');
const {once}=require('node:events');
const {readFile}=require('node:fs/promises');
const {deflateSync}=require('node:zlib');
const {chromium}=require('playwright');
function pngFixture(w,h){
  function chunk(type,data){
    const head=Buffer.alloc(8);head.writeUInt32BE(data.length);head.write(type,4);
    const crc=Buffer.alloc(4);let c=0xffffffff;
    for (const b of Buffer.concat([head.subarray(4),data])){
      c^=b;for(let j=0;j<8;j++)c=(c&1)?(0xedb88320^(c>>>1)):(c>>>1);
    }
    crc.writeUInt32BE((~c)>>>0);return Buffer.concat([head,data,crc]);
  }
  const dims=Buffer.alloc(13);dims.writeUInt32BE(w);dims.writeUInt32BE(h,4);dims[8]=8;dims[9]=2;
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',dims),
    chunk('IDAT',deflateSync(Buffer.alloc((3*w+1)*h))),chunk('IEND',Buffer.alloc(0))]);
}
(async()=>{
  const { createForge2DServer }=await import('../server.mjs');
  const png=pngFixture(512,768);let qaCalls=0,altCalls=0;
  const qa={id:'cf-klein-qa',label:'Cloudflare Klein 4B (QA)',available:true,verifiedFree:false,
    exactSize:[512,768],manualOnly:true,reference:false,seed:false,minSide:512,maxSide:768,step:256,
    models:[{id:'flux-2-klein-4b',label:'FLUX.2 Klein 4B'}],waitSeconds:0,
    generate:({width,height})=>{qaCalls++;assert.equal(width,512);assert.equal(height,768);
      if(qaCalls===2)throw Object.assign(new Error('synthetic quota'),{status:429});
      return {bytes:png,mime:'image/png'};}};
  const alt={...qa,id:'other',label:'Other test provider',manualOnly:false,exactSize:undefined,verifiedFree:true,
    models:[{id:'other',label:'Other',verifiedFree:true}],generate:()=>{altCalls++;throw new Error('unexpected');}};
  const {server}=createForge2DServer({env:{},providers:[alt,qa]});
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const browser=await chromium.launch({executablePath:process.env.FORGE_CHROMIUM||undefined});
  try{
    for(const width of [360,390]){
      qaCalls=0;
      const page=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await page.goto('http://127.0.0.1:'+server.address().port);
      await page.locator('#provider option[value="cf-klein-qa"]').waitFor({state:'attached'});
      await page.locator('#provider').selectOption('cf-klein-qa');
      assert.equal(await page.locator('#width').inputValue(),'512');
      assert.equal(await page.locator('#height').inputValue(),'768');
      assert.equal(await page.locator('#width').evaluate(e=>e.readOnly),true);
      assert.equal(await page.locator('#count').isDisabled(),true);
      assert.equal(await page.locator('#count').inputValue(),'1');
      assert.equal(await page.locator('#fallback-consent-area').isVisible(),false);
      await page.locator('#prompt').fill('Köz Büyücüsü, tek karakter.');
      await page.locator('button[type=submit]').click();
      const original=page.getByRole('button',{name:'Orijinal görseli indir'});
      await original.waitFor();
      assert.equal(await page.getByRole('button',{name:'Düz fonu kaldır'}).count(),0);
      await page.getByRole('button',{name:'Kart boyutunda incele'}).click();
      assert.equal(await page.locator('.card-fit').isVisible(),true);
      const done=page.waitForEvent('download');await original.click();const file=await done;
      assert.deepEqual(await readFile(await file.path()),png);
      await page.locator('button[type=submit]').click();
      await page.getByText('Motor istek sınırı döndürdü',{exact:false}).waitFor();
      assert.equal(qaCalls,2);
      assert.equal(altCalls,0);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      await page.close();
      console.log(width+' px: fixed portre, tek istek, orijinal dosya, 429 otomatik geçiş yok.');
    }
  }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1});
