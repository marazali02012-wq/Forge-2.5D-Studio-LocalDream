import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import v from 'gltf-validator';
const root=process.argv[2];
const generated=['near_front','side','rear_control'];
const chosen=[['prior_front','reused/bust.glb'],...generated.map(n=>[n,'outputs/'+n+'.glb'])];
const result=[];
for(const [name,f] of chosen){
 const bytes=fs.readFileSync(path.join(root,f));
 const l=bytes.readUInt32LE(12);
 const d=JSON.parse(bytes.subarray(20,20+l).toString());
 assert.equal((d.animations??[]).length,0);
 assert.equal((d.skins??[]).length,0);
 const {issues}=await v.validateBytes(new Uint8Array(bytes));
 assert.deepEqual([issues.numErrors,issues.numWarnings],[0,0]);
 const parts=d.meshes.flatMap(m=>m.primitives);
 assert(parts.every(p=>p.attributes.COLOR_0!=null));
 result.push({name,sha256:crypto.createHash('sha256').update(bytes).digest('hex'),
   triangles:parts.reduce((n,p)=>n+d.accessors[p.indices].count/3,0),errors:issues.numErrors,warnings:issues.numWarnings,
   static:true,vertex_color:true,previous_reference:name==='prior_front'});
}
console.log(JSON.stringify(result,null,2));
