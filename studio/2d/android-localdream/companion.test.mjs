import {get} from 'node:http';
import {once} from 'node:events';
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createCompanion} from './companion.mjs';
test('handset companion enforces loopback Host, same Origin and session key before mock dispatch',async()=>{
  const seen=[];
  const {server, key}=createCompanion({
    tokenize:async p=>{seen.push(p);return {count:12,max_length:77}},
    generate:async p=>{seen.push(p);return {png:Buffer.from('fake-test-only'),seed:42,width:512,height:768}}
  });
  server.listen(0,'127.0.0.1');
  await once(server,'listening');
  try {
    const port=server.address().port,url='http://127.0.0.1:'+port;
    const send=(endpoint,p,opts={})=>fetch(url+endpoint,{method:'POST',headers:{
      origin:url,'content-type':'application/json','x-forge-session':key,...opts
    },body:JSON.stringify(p)});
    const html=await fetch(url);
    assert.equal(html.status,200);
    assert.match(html.headers.get('content-security-policy'),/connect-src 'self'/);
    assert.equal((await send('/api/generate',{prompt:'bad'}, {origin:'https://example.com'})).status,403);
    assert.equal((await send('/api/generate',{prompt:'bad'}, {'x-forge-session':'invalid'})).status,403);
    assert.equal(await new Promise((resolve,reject)=>get(url,{headers:{Host:'evil.example'}},r=>{r.resume();resolve(r.statusCode);}).on('error',reject)),403);
    assert.equal((await send('/api/tokenize',{prompt:'bad',url:'https://example.com'})).status,400);
    assert.equal((await send('/api/generate',{prompt:'bad',width:384,height:999})).status,400);
    assert.equal((await send('/api/generate',{prompt:'bad',width:512,height:768,host:'evil.example'})).status,400);
    assert.deepEqual(seen,[]);
    assert.deepEqual(await (await send('/api/tokenize',{prompt:'Turkish İ'})).json(),{count:12,max_length:77});
    const img=await send('/api/generate',{prompt:'A card',width:512,height:768,seed:42});
    assert.equal(img.status,200);
    assert.equal(img.headers.get('content-type'),'image/png');
    assert.equal(img.headers.get('x-image-seed'),'42');
    assert.deepEqual(seen,['Turkish İ',{prompt:'A card',width:512,height:768,seed:42}]);
  } finally { await new Promise(r=>server.close(r)); }
});
