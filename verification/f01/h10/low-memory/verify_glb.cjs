"use strict";
const {readFileSync}=require("node:fs"),{createHash}=require("node:crypto"),assert=require("node:assert/strict");
const {validateBytes}=require("gltf-validator");
const refs=["51554d5e90c677b3e1494443970bca57fbc0e75ab0b736051e4da4140c214669","3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae"];
(async()=>{
 const out={};
 for(const [dir,mode] of [["lowmem-stock","stock"],["lowmem-candidate","mmap"]]){
  const measurement=JSON.parse(readFileSync(dir+".json"));assert.equal(measurement.memory.coverage_ok,true);assert.equal(measurement.cpu_threads,4);
  const files=[];
  for(const [i,job] of measurement.jobs.entries()){
   assert.equal(job.cpu_weights_loader,mode);
   const raw=readFileSync(dir+"/"+job.file),sha256=createHash("sha256").update(raw).digest("hex");
   const check=await validateBytes(new Uint8Array(raw));assert.equal(sha256,refs[i]);assert.deepEqual([check.issues.numErrors,check.issues.numWarnings],[0,0]);
   files.push({model:job.model,sha256,errors:0,warnings:0});
  }
  assert.equal(files.length,2);out[mode]=files;
 }
 console.log(JSON.stringify(out,null,2));
})().catch(e=>{console.error(e);process.exitCode=1});
