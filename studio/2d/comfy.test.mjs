import test from 'node:test';
import assert from 'node:assert/strict';
import {deflateSync, crc32} from 'node:zlib';
import { generateComfy, comfyAvailable } from './comfy.mjs';

const env = {
  COMFY_ENABLED:'1', COMFY_BASE_URL:'https://example.test',
  COMFY_CHECKPOINT:'sd_xl_base_1.0.safetensors', COMFY_API_TOKEN:'owned-test-secret-abcdefghijklmnop',
};
const input = {prompt:'Özgün orman muhafızı', width:1024,height:1024,seed:7};
const id = 'd51d4a9c-ed8f-4ac6-bccd-f2bf5a5df854';
const json = (obj,status=200) => Response.json(obj,{status});
const pngFixture = (width=1024,height=1024) => {
  const hdr = Buffer.alloc(13); hdr.writeUInt32BE(width,0); hdr.writeUInt32BE(height,4);
  hdr[8] = 8;
  const chunk = (type,data)=>{
    const out=Buffer.alloc(data.length+12);
    out.writeUInt32BE(data.length,0); out.write(type,4); data.copy(out,8);
    out.writeUInt32BE(crc32(out.subarray(4,8+data.length)),8+data.length);
    return out;
  };
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',hdr),
    chunk('IDAT',deflateSync(Buffer.alloc((width+1)*height))),chunk('IEND',Buffer.alloc(0))]);
};

test('fixed stock SDXL graph, token server-side, only own output', async () => {
  let prefix;
  const calls = [];
  const result = await generateComfy({...input, baseUrl:'https://untrusted.test', checkpoint:'ignored'},env,async (url,opts) => {
    assert.equal(url.origin, 'https://example.test'); assert.equal(opts.redirect,'error');
    assert.equal(opts.headers.Authorization, 'Bearer ' + env.COMFY_API_TOKEN);
    calls.push(url.pathname);
    if (url.pathname==='/prompt') {
      const graph=JSON.parse(opts.body).prompt;
      assert.deepEqual(graph['4'].inputs,{width:1024,height:1024,batch_size:1});
      assert.equal(graph['5'].inputs.seed,7);
      assert.equal(graph['1'].inputs.ckpt_name,env.COMFY_CHECKPOINT);
      assert.equal(graph['2'].inputs.text,input.prompt);
      assert.equal(opts.method,'POST');
      prefix=graph['7'].inputs.filename_prefix;
      return json({prompt_id:id});
    }
    if (url.pathname==='/history/'+id) return json({[id]: {outputs:{7:{images:[{type:'output', subfolder:'', filename:prefix+'_00001_.png'}]}}}});
    assert.equal(url.searchParams.get('filename'),prefix+'_00001_.png');
    return new Response(pngFixture());
  });
  assert.equal(result.mime,'image/png'); assert.equal(result.model,'sdxl');
  assert.deepEqual(calls,['/prompt','/history/'+id,'/view']);
});
test('disabled, insecure transport, bad token/checkpoint, and unsupported images fail closed', async () => {
  const noFetch = () => { throw new Error('fetch must not execute'); };
  for (const e of [{...env,COMFY_ENABLED:''},{...env,COMFY_BASE_URL:'http://public.example.test'},
      {...env,COMFY_BASE_URL:'https://a:b@example.test/'}, {...env,COMFY_BASE_URL:'https://example.test/api'},
      {...env,COMFY_API_TOKEN:'too-short'}, {...env,COMFY_CHECKPOINT:'../sdxl.safetensors'}]) {
    assert.equal(comfyAvailable(e),false);
    await assert.rejects(generateComfy(input,e,noFetch),{status:503});
  }
  for (const i of [{...input,reference:'img'},{...input,model:'flux'},{...input,width:1025},
      {...input,width:1536,height:1536},{...input,seed:1.5},{...input,prompt:'  '}]) {
    await assert.rejects(generateComfy(i,env,noFetch),{status:400});
  }
  assert.equal(comfyAvailable(env),true);
});
test('foreign filenames and empty results cannot trigger a download', async () => {
  for (const entry of [
    {outputs:{7:{images:[{type:'output',subfolder:'..',filename:'foo.png'}]}}},
    {status:{completed:true}},
  ]) {
    let calls=0;
    await assert.rejects(generateComfy(input,env,async (u)=>{
      calls++;
      if(u.pathname==='/prompt') return json({prompt_id:id});
      return json({[id]:entry});
    }),{status:502});
    assert.equal(calls,2);
  }
});
test('quota and server failures mapped, response body not leaked', async () => {
  await assert.rejects(generateComfy(input,env,async()=>json({secret:'no disclosure'},429)),{status:429});
  await assert.rejects(generateComfy(input,env,async()=>json({secret:'no disclosure'},401)),{status:503});
});
test('pre-aborted upstream signal does not start a job', async () => {
  const ctrl=new AbortController(); ctrl.abort(); let called=false;
  await assert.rejects(generateComfy({...input,signal:ctrl.signal},env,async()=>{
    called=true; return json({prompt_id:id});
  }),{status:504});
  assert.equal(called,false);
});
test('reject lying PNG dimensions and oversized upstream JSON', async () => {
  let prefix;
  await assert.rejects(generateComfy(input,env,async (url,opts)=>{
    if (url.pathname==='/prompt') {
      prefix=JSON.parse(opts.body).prompt['7'].inputs.filename_prefix;
      return json({prompt_id:id});
    }
    if (url.pathname.startsWith('/history/')) return json({[id]:{outputs:{7:{images:[{type:'output',subfolder:'',filename:prefix+'_00001_.png'}]}}}});
    return new Response(pngFixture(256,256));
  }),{status:502});
  await assert.rejects(generateComfy(input,env,async()=>new Response('{"not":"trusted"}',{headers:{'Content-Length':'262145'}})),{status:502});
});

test('opt-in authenticated upload drives a stock SDXL img2img graph with no reference URL', async () => {
  const reference='data:image/png;base64,' + pngFixture(256,256).toString('base64');
  const active = {...env,COMFY_IMG2IMG:'1'};
  let refName, prefix;
  const calls=[];
  const result=await generateComfy({...input,reference},active,async (url,opts)=>{
    calls.push(url.pathname);
    assert.equal(url.origin,'https://example.test');
    assert.equal(opts.redirect,'error');
    assert.equal(opts.headers.Authorization,'Bearer ' + env.COMFY_API_TOKEN);
    if (url.pathname === '/upload/image') {
      assert.equal(opts.method,'POST');
      const img=opts.body.get('image');
      assert.equal(img.type,'image/png');
      assert.deepEqual(Buffer.from(await img.arrayBuffer()),pngFixture(256,256));
      assert.equal(opts.body.get('type'),'input');
      assert.equal(opts.body.get('overwrite'),'false');
      refName=img.name;
      assert.match(refName,/^forge2d_[0-9a-f]{32}_ref\.png$/);
      return json({name:refName,type:'input',subfolder:''});
    }
    if (url.pathname==='/prompt') {
      const graph=JSON.parse(opts.body).prompt;
      assert.deepEqual(graph[8],{class_type:'LoadImage',inputs:{image:refName}});
      assert.equal(graph[9].inputs.crop,'center');
      assert.equal(graph[9].inputs.width,1024);
      assert.equal(graph[4].class_type,'VAEEncode');
      assert.equal(graph[5].inputs.denoise,0.55);
      prefix=graph[7].inputs.filename_prefix;
      return json({prompt_id:id});
    }
    if (url.pathname==='/history/'+id) return json({[id]: {outputs:{7:{images:[{type:'output',subfolder:'',filename:prefix+'_00001_.png'}]}}}});
    return new Response(pngFixture());
  });
  assert.equal(result.mime,'image/png');
  assert.deepEqual(calls,['/upload/image','/prompt','/history/'+id,'/view']);
});

test('reference is denied without opt-in, malformed/large inputs never leave, and renamed uploads cannot queue', async () => {
  const reference='data:image/png;base64,' + pngFixture(256,256).toString('base64');
  const never=()=>{ assert.fail('unexpected fetch'); };
  await assert.rejects(generateComfy({...input,reference},env,never),{status:400});
  const optedIn={...env,COMFY_IMG2IMG:'1'};
  for (const malformed of ['https://user.test/private-reference.png', reference.replace('image/png','image/webp'), 'data:image/png;base64,' + 'A'.repeat(3*1024*1024)]) {
    await assert.rejects(generateComfy({...input,reference:malformed},optedIn,never),{status:400});
  }
  let calls=0;
  await assert.rejects(generateComfy({...input,reference},optedIn,async (url)=>{
    calls++;
    assert.equal(url.pathname,'/upload/image');
    return json({type:'input',name:'../../another-user.png',subfolder:''});
  }),{status:502});
  assert.equal(calls,1);
});
