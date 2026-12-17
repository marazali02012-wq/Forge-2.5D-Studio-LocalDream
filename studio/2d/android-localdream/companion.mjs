import {createServer} from 'node:http';
import {randomBytes,timingSafeEqual} from 'node:crypto';
import {readFile,access} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const BIND='127.0.0.1', DEFAULT_PORT=8786, MAX_BODY=8*1024;
const SIZE=new Set(['384x384','512x512','512x768']);
const ALLOWED=new Map([['/',['index.html','text/html; charset=utf-8']],['/app.mjs',['app.mjs','text/javascript; charset=utf-8']],['/style.css',['style.css','text/css; charset=utf-8']]]);
const HEADERS={
  'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
  'Cross-Origin-Resource-Policy':'same-origin','X-Frame-Options':'DENY',
  'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; img-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
};
class Invalid extends Error { constructor(status,msg){super(msg);this.status=status;} }
async function body(req){
  if(!/^application\/json(?:\s*;.*)?$/i.test(req.headers['content-type']||'')) throw new Invalid(415,'JSON gerekli.');
  if(Number(req.headers['content-length'])>MAX_BODY) throw new Invalid(413,'İstek çok büyük.');
  const chunks=[];let bytes=0;
  try{
    // Preserve keep-alive semantics when rejecting an oversized streamed body.
    for await(const c of req.iterator({destroyOnReturn:false})){
      bytes+=c.length;if(bytes>MAX_BODY){req.resume();throw new Invalid(413,'İstek çok büyük.');}chunks.push(c);
    }
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  }catch(e){if(e instanceof Invalid)throw e; throw new Invalid(400,'JSON okunamadı.');}
}
function parse(input,tokenizeOnly){
  const keys=tokenizeOnly?['prompt']:['prompt','width','height','seed'];
  if(!input||Array.isArray(input)||typeof input!=='object'||Object.keys(input).some(k=>!keys.includes(k))) throw new Invalid(400,'Geçersiz istek alanı.');
  const p=typeof input.prompt==='string'?input.prompt.trim():'';
  if(!p||Buffer.byteLength(p,'utf8')>1600) throw new Invalid(400,'Komut 1–1600 UTF-8 baytı olmalı.');
  if(tokenizeOnly)return p;
  const {width,height,seed}=input;
  if(!Number.isInteger(width)||!Number.isInteger(height)||!SIZE.has(width+'x'+height)
    ||(seed!==undefined&&(!Number.isInteger(seed)||seed<0||seed>0xffffffff)))throw new Invalid(400,'Boyut veya tohum geçersiz.');
  return {prompt:p,width,height,...(seed!==undefined?{seed}:{})};
}
export function createCompanion({tokenize,generate}){
  if(typeof tokenize!=='function'||typeof generate!=='function') throw new TypeError('Local Dream adapter required.');
  const key=randomBytes(24).toString('hex');
  let busy=false;
  const server=createServer(async(req,res)=>{
    const send=(status,mime,data,extra={})=>{if(!res.destroyed&&!res.headersSent){res.writeHead(status,{...HEADERS,'Content-Type':mime,...extra});res.end(data);}};
    const json=(status,value)=>send(status,'application/json; charset=utf-8',JSON.stringify(value));
    try{
      const origin='http://'+BIND+':'+server.address().port;
      if(req.headers.host!==new URL(origin).host||req.socket.remoteAddress!==BIND)throw new Invalid(403,'Yalnız bu telefonun yerel adresi.');
      if(req.method==='GET'&&ALLOWED.has(req.url)){
        const [file,mime]=ALLOWED.get(req.url);
        return send(200,mime,await readFile(new URL(file,import.meta.url)));
      }
      if(req.method!=='POST'||!['/api/tokenize','/api/generate'].includes(req.url))throw new Invalid(404,'Adres bulunamadı.');
      const candidate=req.headers['x-forge-session'];
      if(req.headers.origin!==origin||
        (req.headers['sec-fetch-site']&&req.headers['sec-fetch-site']!=='same-origin')||
        typeof candidate!=='string'||!/^[0-9a-f]{48}$/.test(candidate)||
        !timingSafeEqual(Buffer.from(candidate),Buffer.from(key)))throw new Invalid(403,'Bu yerel oturum doğrulanmadı.');
      const isTokens=req.url==='/api/tokenize',input=parse(await body(req),isTokens);
      if(busy)throw new Invalid(409,'Bir yerel istek işleniyor. Sonucunu bekle.');
      busy=true;
      const controller=new AbortController();
      const stop=()=>{if(!res.writableFinished)controller.abort();};
      res.once('close',stop);
      try{
        if(isTokens)return json(200,await tokenize(input,{signal:controller.signal}));
        const result=await generate(input,{signal:controller.signal});
        send(200,'image/png',result.png,{'X-Image-Seed':String(result.seed),'X-Image-Width':String(result.width),'X-Image-Height':String(result.height)});
      }finally{busy=false;res.off('close',stop);}
    }catch(e){
      const known=[400,403,404,409,413,415,502,503,504].includes(e?.status);
      const msgs={502:'Local Dream geçerli sonuç vermedi.',503:'Önce Local Dream’de bir model aç.',504:'Yerel motor zamanında yanıt vermedi.'};
      json(known?e.status:502,{error:e instanceof Invalid?e.message:(msgs[e?.status]||msgs[502])});
    }
  });
  server.headersTimeout=10000;server.requestTimeout=15000;
  return {server,key};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  // An ordinary laptop/server run must not claim to be the same handset.
  try{await access('/system/bin/getprop');}
  catch{console.error('Bu yardımcı yalnız Local Dream’in kurulu olduğu Android telefondaki Termux için.');process.exit(1);}
  const {tokenize,generate}=await import('./localdream.mjs');
  const {server,key}=createCompanion({tokenize,generate});
  server.listen(DEFAULT_PORT,BIND,()=>console.log('Bu telefonda aç: http://'+BIND+':'+DEFAULT_PORT+'/#'+key));
}
