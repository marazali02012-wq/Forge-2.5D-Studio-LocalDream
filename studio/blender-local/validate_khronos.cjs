const fs=require('node:fs');
const path=require('node:path');
const validator=require('gltf-validator');
(async()=>{
 const root=process.argv[2], output=process.argv[3];
 let result={};
 for(const entry of fs.readdirSync(root,{withFileTypes:true})){
  if(!entry.isDirectory())continue;
  const f=path.join(root,entry.name,entry.name+'.glb');
  const v=await validator.validateBytes(fs.readFileSync(f),{uri:path.basename(f),maxIssues:100});
  result[entry.name]={...v.issues,validatorVersion:v.validatorVersion};
 }
 fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n');
 console.log(Object.fromEntries(Object.entries(result).map(([k,v])=>[k,[v.numErrors,v.numWarnings]])));
 if(!Object.keys(result).length||Object.values(result).some(v=>v.numErrors||v.numWarnings))process.exitCode=1;
})().catch(error=>{console.error(error);process.exitCode=1});
