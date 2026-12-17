import {deflateSync} from 'node:zlib';
const LOOP='http://127.0.0.1:8081', TOKEN_TIMEOUT=8000, IMAGE_TIMEOUT=600000, MAX_SSE=2*1024*1024;
class LocalError extends Error {constructor(status){super('Local Dream işlem hatası ('+status+')');this.status=status;}}
const table=Uint32Array.from({length:256},(_,n)=>{
  let c=n;for(let i=0;i<8;i++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c;
});
function part(type,data){
  const t=Buffer.from(type), dest=Buffer.allocUnsafe(12+data.length);
  dest.writeUInt32BE(data.length,0); t.copy(dest,4); data.copy(dest,8);
  let crc=0xffffffff;for(const b of dest.subarray(4,8+data.length))crc=table[(crc^b)&255]^(crc>>>8);
  dest.writeUInt32BE((crc^0xffffffff)>>>0,8+data.length);return dest;
}
function png(width,height,rgb){
  const head=Buffer.alloc(13);head.writeUInt32BE(width,0);head.writeUInt32BE(height,4);head[8]=8;head[9]=2;
  const stride=width*3,scan=Buffer.alloc((stride+1)*height);
  for(let row=0;row<height;row++)rgb.copy(scan,(stride+1)*row+1,stride*row,stride*(row+1));
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),part('IHDR',head),part('IDAT',deflateSync(scan,{level:5})),part('IEND',Buffer.alloc(0))]);
}
async function readLimited(res,max){
  if(!res.body)throw new LocalError(502);
  const reader=res.body.getReader(), chunks=[];let total=0,done=false;
  try{
    for(;;){
      const next=await reader.read();
      if(next.done){done=true;break;}
      total+=next.value.byteLength;if(total>max)throw new LocalError(502);
      chunks.push(Buffer.from(next.value));
    }
    return Buffer.concat(chunks).toString('utf8');
  }finally{if(!done)await reader.cancel().catch(()=>{});reader.releaseLock();}
}
async function parseSSE(response){
  if(!response.body)throw new LocalError(502);
  const reader=response.body.getReader(),utf8=new TextDecoder();
  let buf='',total=0,done=false;
  try{
    for(;;){
      const next=await reader.read();
      if(next.value){total+=next.value.byteLength;if(total>MAX_SSE)throw new LocalError(502);}
      buf+=utf8.decode(next.value,{stream:!next.done});
      for(;;){
        const end=/\r?\n\r?\n/.exec(buf);
        if(!end)break;
        const event=buf.slice(0,end.index).split(/\r?\n/);buf=buf.slice(end.index+end[0].length);
        const name=event.find(s=>s.startsWith('event:'))?.slice(6).trim();
        if(name==='progress')continue;
        const data=event.filter(s=>s.startsWith('data:')).map(s=>s.slice(5).trimStart()).join('\n');
        if(!data)continue;
        let result;try{result=JSON.parse(data);}catch{throw new LocalError(502);}
        if(name==='error'||result?.type==='error')throw new LocalError(502);
        if((!name||name==='complete')&&result?.type==='complete')return result;
      }
      if(next.done){done=true;break;}
    }
    throw new LocalError(502);
  }finally{if(!done)await reader.cancel().catch(()=>{});reader.releaseLock();}
}
export function createLocalDream(fetchImpl=globalThis.fetch){
  async function call(path,body,ms,signal,parse){
    const deadline=AbortSignal.timeout(ms), active=signal?AbortSignal.any([signal,deadline]):deadline;
    try{
      const res=await fetchImpl(LOOP+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),redirect:'error',signal:active});
      if(!res.ok){await res.body?.cancel().catch(()=>{});throw new LocalError(res.status===404?503:502);}
      return await parse(res);
    }catch(e){if(active.aborted)throw new LocalError(504);if(e instanceof LocalError)throw e;throw new LocalError(e instanceof TypeError?503:502);}
  }
  return {
    tokenize(prompt,{signal}={}){
      return call('/tokenize',{prompt},TOKEN_TIMEOUT,signal,async res=>{
        if(!/^application\/json\b/i.test(res.headers.get('content-type')||''))throw new LocalError(502);
        const {count,max_length}=JSON.parse(await readLimited(res,4096));
        if(!Number.isInteger(count)||count<1||count>4096||max_length!==77)throw new LocalError(502);
        return {count,max_length};
      });
    },
    generate({prompt,width,height,seed},{signal}={}){
      if(!((width===384&&height===384)||(width===512&&(height===512||height===768))))throw new LocalError(400);
      return call('/generate',{prompt,width,height,seed,negative_prompt:'',steps:12,cfg:7.5,scheduler:'dpm',use_opencl:false,show_diffusion_process:false},IMAGE_TIMEOUT,signal,async res=>{
        if(!/^text\/event-stream\b/i.test(res.headers.get('content-type')||''))throw new LocalError(502);
        const result=await parseSSE(res);
        if(result.width!==width||result.height!==height||result.channels!==3||typeof result.image!=='string'||result.image.length!==Math.ceil(width*height*3/3)*4||
          !Number.isInteger(result.seed)||result.seed<0||result.seed>0xffffffff)throw new LocalError(502);
        const rgb=Buffer.from(result.image,'base64');
        if(rgb.length!==width*height*3||rgb.toString('base64')!==result.image)throw new LocalError(502);
        return {png:png(width,height,rgb),width,height,seed:result.seed};
      });
    }
  };
}
export const {tokenize,generate}=createLocalDream();
