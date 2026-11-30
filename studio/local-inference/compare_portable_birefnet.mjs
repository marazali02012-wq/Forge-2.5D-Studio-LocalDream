import {pipeline,env,RawImage} from '@huggingface/transformers';
import fs from 'node:fs/promises';
import sharp from 'sharp';
import {performance} from 'node:perf_hooks';
import path from 'node:path';
env.allowLocalModels=false;
const root=process.argv[2];
const t=performance.now();
const segment=await pipeline('background-removal','onnx-community/BiRefNet_lite-ONNX',{revision:'de15b22ba131738a16dff04aab8bdf8dc32e3ac1',dtype:'fp32',device:'cpu'});
const load=(performance.now()-t)/1000;
try{
 for(const name of (await fs.readdir(root)).sort()){
  const dir=path.join(root,name);
  if(!(await fs.stat(dir)).isDirectory())continue;
  const {data,info}=await sharp(path.join(dir,'input.png')).removeAlpha().raw().toBuffer({resolveWithObject:true});
  if(info.channels!==3)throw Error('invalid RGB');
  const im=new RawImage(new Uint8ClampedArray(data),info.width,info.height,3);
  const times=[];let result;
  for(let i=0;i<2;i++){const t=performance.now();result=(await segment([im]))[0];times.push((performance.now()-t)/1000);}
  if(result.channels!==4||result.width!==info.width||result.height!==info.height)throw Error('invalid result');
  const alpha=Buffer.alloc(info.width*info.height);
  for(let i=0;i<alpha.length;i++)alpha[i]=result.data[i*4+3];
  await sharp(alpha,{raw:{width:info.width,height:info.height,channels:1}}).png().toFile(path.join(dir,'birefnet.png'));
  await fs.writeFile(path.join(dir,'birefnet.json'),JSON.stringify({seconds:times,load_seconds:load,peak_rss_mib:process.resourceUsage().maxRSS/1024}));
 }
}finally{await segment.dispose();}
