// Existing Forge SAM2.1 tiny model and candidate policy; same test clicks.
import fs from 'node:fs/promises';
import sharp from 'sharp';
import {Sam2Model,AutoProcessor,RawImage,env} from '@huggingface/transformers';
env.allowLocalModels=false;
const id='onnx-community/sam2.1-hiera-tiny-ONNX';
const t=performance.now();
const [model,processor]=await Promise.all([Sam2Model.from_pretrained(id,{dtype:'fp16',device:'cpu'}),AutoProcessor.from_pretrained(id)]);
const load=(performance.now()-t)/1000;
try{
 for(const dir of process.argv.slice(2)){
  const image=await RawImage.read(dir+'/input.png');
  const points=JSON.parse(await fs.readFile(dir+'/points.json','utf8'));
  const started=performance.now();
  const input=await processor(image,{input_points:[[points.map(p=>p.slice(0,2))]],input_labels:[[points.map(p=>p[2])]]});
  const out=await model(input);
  const masks=await processor.post_process_masks(out.pred_masks,input.original_sizes,input.reshaped_input_sizes);
  const tensor=masks[0];const [,count,h,w]=tensor.dims;
  if(w!==image.width||h!==image.height)throw Error('unexpected shape');
  const candidates=[];
  for(let k=0;k<count;k++){
    const buf=Buffer.alloc(w*h);let n=0;
    for(let i=0;i<buf.length;i++){if(tensor.data[k*buf.length+i]){buf[i]=255;n++}}
    candidates.push({k,buf,coverage:n/buf.length,score:Number(out.iou_scores.data[k]),fits:points.every(([x,y,l])=>Boolean(buf[y*w+x])===Boolean(l))});
  }
  const fits=candidates.filter(m=>m.coverage>=.01&&m.fits);
  const objects=fits.filter(m=>m.coverage<=.6);
  const chosen=(objects.length?objects:fits.length?fits:candidates).sort((a,b)=>b.score-a.score)[0];
  await sharp(chosen.buf,{raw:{width:w,height:h,channels:1}}).png().toFile(dir+'/sam2.png');
  await fs.writeFile(dir+'/sam2.json',JSON.stringify({seconds:(performance.now()-started)/1000,load_seconds:load,score:chosen.score,chosen:chosen.k,peak_rss_mib:process.resourceUsage().maxRSS/1024},null,2));
 }
}finally{await model.dispose()}
