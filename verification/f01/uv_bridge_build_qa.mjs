// Build integration check; does not replace browser or GPU tests.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
const root=fileURLToPath(new URL('../../',import.meta.url));
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'forge-uv-build-'));
try{
 const out=path.join(tmp,'editor.html');
 execFileSync(process.execPath,[path.join(root,'studio/cloud-ai/ai_import_patch.mjs'),path.join(root,'Forge_R70_17_Offline_3D_Modeler.html'),out],{stdio:'pipe'});
 const html=fs.readFileSync(out,'utf8');
 for(const marker of ['function forgeUvBridge(','function forgeUvPreview(','const forgeUvController=forgeUvBridge','new ResizeObserver(()=>draw()).observe(cv)','factor:factor.slice(0,3)'])assert.ok(html.includes(marker),marker);
 const script=html.slice(html.indexOf('<script>')+8,html.lastIndexOf('</script>'));
 new Function(script);
 console.log('5/5 build integration markers; JS syntax OK');
}finally{fs.rmSync(tmp,{recursive:true,force:true})}
