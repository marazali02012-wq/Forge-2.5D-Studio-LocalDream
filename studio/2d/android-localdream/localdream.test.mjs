import {inflateSync} from 'node:zlib';
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createLocalDream} from './localdream.mjs';
const rgb=Buffer.alloc(512*768*3,100).toString('base64');
const response=({sizeOK=true,type='complete',image=rgb}={})=>new Response(
  'event: '+type+'\ndata: '+JSON.stringify({type,image,channels:3,width:512,height:sizeOK?768:769,seed:14})+'\r\n\r\n',
  {headers:{'Content-Type':'text/event-stream; charset=utf-8'}}
);
test('fixed handset loopback, raw RGB to a valid PNG header, no auth/redirect/prompt mutation',async()=>{
  const seen=[];
  const client=createLocalDream(async(url,opts)=>{
    seen.push([url,opts]);
    return url.endsWith('/tokenize')?Response.json({count:12,max_length:77}):response();
  });
  assert.deepEqual(await client.tokenize('Türkçe'),{count:12,max_length:77});
  const out=await client.generate({prompt:'Türkçe',width:512,height:768,seed:14});
  assert.deepEqual(seen.map(x=>x[0]),['http://127.0.0.1:8081/tokenize','http://127.0.0.1:8081/generate']);
  assert.ok(seen.every(x=>x[1].redirect==='error'));
  assert.equal(JSON.parse(seen[1][1].body).use_opencl,false);
  assert.equal(JSON.parse(seen[1][1].body).size,undefined);
  assert.equal(JSON.parse(seen[1][1].body).prompt,'Türkçe');
  assert.equal(out.seed,14);
  assert.equal(out.png.readUInt32BE(16),512);
  assert.equal(out.png.readUInt32BE(20),768);
  const idatLen=out.png.readUInt32BE(33);
  assert.equal(out.png.subarray(37,41).toString(),'IDAT');
  const scan=inflateSync(out.png.subarray(41,41+idatLen));
  assert.equal(scan.length,(512*3+1)*768);
  assert.equal(scan[0],0);assert.equal(scan[1],100);assert.equal(scan.at(-1),100);
});
test('no image for shape mismatch, invalid bytes or missing completion',async()=>{
  for(const fixture of [{sizeOK:false},{image:'wrong'},{type:'progress',image:''}]){
    await assert.rejects(createLocalDream(async()=>response(fixture)).generate({prompt:'TR',width:512,height:768}),{status:502});
  }
});
