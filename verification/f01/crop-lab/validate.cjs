const fs=require('node:fs'),v=require('gltf-validator');
(async()=>{
 const rows={};
 for(const f of process.argv.slice(2)){
   const report=await v.validateBytes(new Uint8Array(fs.readFileSync(f)),{maxIssues:50});
   rows[f.split('/').slice(-2).join('/')]=report;
   if(report.issues.numErrors||report.issues.numWarnings) process.exitCode=1;
 }
 console.log(JSON.stringify(rows,null,2));
})().catch(e=>{console.error(e);process.exitCode=1});
