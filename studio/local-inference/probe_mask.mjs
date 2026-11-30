// Reuses the project's already tested BiRefNet-lite Transformers.js pipeline.
// Pinned upstream version, real inference, no hand-drawn or generated fixture mask.
import {pipeline,env,RawImage} from '@huggingface/transformers';
import sharp from 'sharp';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
const [input,output]=process.argv.slice(2);
if(!input||!output)throw Error('input and output paths required');
env.allowLocalModels=false;
const rev='de15b22ba131738a16dff04aab8bdf8dc32e3ac1';
const source=await fs.readFile(input);
const {data,info}=await sharp(source).rotate().removeAlpha().raw().toBuffer({resolveWithObject:true});
if(info.channels!==3||info.width*info.height>12_000_000)throw Error('invalid source');
const t=Date.now();
const segment=await pipeline('background-removal','onnx-community/BiRefNet_lite-ONNX',{revision:rev,dtype:'fp32',device:'cpu'});
try{
  const result=await segment([new RawImage(new Uint8ClampedArray(data),info.width,info.height,3)]);
  const im=Array.isArray(result)?result[0]:result;
  if(im.channels!==4||im.width!==info.width||im.height!==info.height)throw Error('invalid alpha output');
  let foreground=0,transparent=0;
  const rgba=Buffer.from(im.data);
  for(let i=0;i<info.width*info.height;i++){
    foreground+=rgba[i*4+3]>=128?1:0;
    transparent+=rgba[i*4+3]<13?1:0;
    for(let c=0;c<3;c++)rgba[i*4+c]=data[i*3+c];
  }
  const n=info.width*info.height;
  if(foreground/n<=.01||foreground/n>=.85||transparent/n<.03)throw Error('mask rejected: empty or whole page');
  await sharp(rgba,{raw:{width:info.width,height:info.height,channels:4}}).png().toFile(output);
  const report={model:'onnx-community/BiRefNet_lite-ONNX',revision:rev,source_sha256:crypto.createHash('sha256').update(source).digest('hex'),mask_sha256:crypto.createHash('sha256').update(await fs.readFile(output)).digest('hex'),foreground_share:foreground/n,transparent_share:transparent/n,elapsed_ms:Date.now()-t};
  await fs.writeFile(output+'.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await segment.dispose()}
