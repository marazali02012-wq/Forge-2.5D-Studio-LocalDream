const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
const lab=path.resolve(__dirname,'../forge-f01-speed-study/local-live/full-lab');
const {chromium}=require(lab+'/node_modules/playwright'),validator=require(lab+'/node_modules/gltf-validator');
(async()=>{const raw=fs.readFileSync('run/50-triposg-bf16.glb'),vr=await validator.validateBytes(raw);
const browser=await chromium.launch({executablePath:lab+'/pw-browsers/chromium_headless_shell-1194/chrome-linux/headless_shell',args:['--no-sandbox']});
try{
 const page=await browser.newPage({offline:true});let alert=null;
 page.on('dialog',async d=>{alert=d.message();await d.accept();});
 await page.goto(pathToFileURL(lab+'/Forge_R70_34_Studio.html').href);
 await page.waitForFunction(()=>typeof parseForgeAiGLB==='function');
 const src=path.resolve('run/50-triposg-bf16.glb');
 await page.locator('#forgeAiFile').setInputFiles(src);
 await page.waitForTimeout(1000);
 if(!alert)alert=await page.evaluate(()=>document.getElementById('msg')?.textContent??'');
 assert.match(alert,/en fazla 8 MB/i);
 const r={bytes:raw.length,editorAlert:alert,errors:vr.issues.numErrors,warnings:vr.issues.numWarnings,infos:vr.issues.numInfos};
 console.log(JSON.stringify(r));fs.writeFileSync('run/raw-editor-limit.json',JSON.stringify(r,null,2));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
