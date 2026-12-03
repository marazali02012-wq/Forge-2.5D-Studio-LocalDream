import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import assert from "node:assert/strict";
import v from "gltf-validator";

const [a,b]=process.argv.slice(2);
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
for(const f of ["1.glb","2.glb","3.glb"]){
 const x=fs.readFileSync(path.join(a,f));
 const y=fs.readFileSync(path.join(b,f));
 assert(x.equals(y), f+" differs");
 for(const [arm,bytes] of [["baseline",x],["mmap",y]]){
  const {issues}=await v.validateBytes(new Uint8Array(bytes));
  assert.deepEqual([issues.numErrors,issues.numWarnings],[0,0]);
  console.log(JSON.stringify({arm,file:f,sha256:sha(bytes),errors:issues.numErrors,warnings:issues.numWarnings,infos:issues.numInfos}));
 }
}
