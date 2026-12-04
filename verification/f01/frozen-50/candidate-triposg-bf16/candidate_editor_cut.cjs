const fs=require('fs'),assert=require('node:assert/strict'),p=require('path'),{pathToFileURL}=require('url');
const lab=p.resolve(__dirname,'../forge-f01-speed-study/local-live/full-lab');
const {chromium}=require(lab+'/node_modules/playwright'), validator=require(lab+'/node_modules/gltf-validator');
const doc=b=>JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
const counts=j=>j.meshes.flatMap(m=>m.primitives.map(x=>j.accessors[x.indices??x.attributes.POSITION].count/3)).reduce((a,b)=>a+b,0);
(async()=>{const browser=await chromium.launch({executablePath:lab+'/pw-browsers/chromium_headless_shell-1194/chrome-linux/headless_shell',args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--allow-file-access-from-files']});try{
const rows=[];for(const name of ['50-triposg-bf16-plate-cut-editor']){
 const ctx=await browser.newContext({viewport:{width:800,height:360},offline:true,hasTouch:true,isMobile:true,acceptDownloads:true}), page=await ctx.newPage(), pageErrors=[];
 page.on('pageerror',e=>pageErrors.push(e.message));
 page.on('dialog',d=>d.accept());
 await page.goto(pathToFileURL(lab+'/Forge_R70_34_Studio.html').href);
 await page.waitForFunction(()=>typeof parseForgeAiGLB==='function');
 const src=p.join(__dirname,'run',name+'.glb'),raw=fs.readFileSync(src), expected=counts(doc(raw));
 const source=await validator.validateBytes(raw);
 await page.locator('#forgeAiFile').setInputFiles(src);
 await page.waitForFunction(n=>parts[0]?.type==='aiMesh'&&parts[0].geometry.i.length===n*3,expected);
 await page.locator('#quickThree').click();await page.waitForFunction(n=>threeEnabled&&three.renderer.info.render.triangles===n,expected);
 const shown=await page.evaluate(()=>({triangles:three.renderer.info.render.triangles,valid:validPart(parts[0])}));
 assert.equal(shown.triangles,expected);assert.ok(shown.valid);
 await page.screenshot({path:p.join(__dirname,'run',name+'-editor.png')});
 const q=page.waitForEvent('download'); await page.locator('#save').click(); const dst=p.join(__dirname,'run',name+'-export.glb');await(await q).saveAs(dst);
 const saved=fs.readFileSync(dst), exported=await validator.validateBytes(saved);assert.equal(counts(doc(saved)),expected);
 assert.equal(source.issues.numErrors+source.issues.numWarnings+exported.issues.numErrors+exported.issues.numWarnings,0);
 assert.deepEqual(pageErrors,[]);
 rows.push({name,...shown,source:source.issues,exported:exported.issues,pageErrors});
 await ctx.close();
}fs.writeFileSync(p.join(__dirname,'run','editor-cut-result.json'),JSON.stringify(rows,null,2));}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});
