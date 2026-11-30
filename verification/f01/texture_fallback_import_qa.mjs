import fs from 'node:fs';
import assert from 'node:assert/strict';
const JPEG="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAIDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAT/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAABf/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/ALQDoV//2Q==";
const decode64=s=>Uint8Array.from(Buffer.from(s,'base64'));
const source=fs.readFileSync(new URL('../../studio/cloud-ai/ai_import_patch.mjs',import.meta.url),'utf8');
const rt=JSON.parse(source.match(/const runtime=("(?:\\.|[^"\\])*");/)[1]);const parser=rt.slice(0,rt.indexOf("$('forgeAiImport')"));const valid=source.match(/function validAiGeometry\(g\)\{.*?\}\\nfunction validPart/)[0].split("\\n")[0];const parse=new Function('TextDecoder','btoa',valid+'\n'+parser+'\nreturn parseForgeAiGLB;')(TextDecoder,btoa);
function fixture(mode){
 const pos=[0,0,0,1,0,0,0,1,0],nor=[0,0,1,0,0,1,0,0,1],colors=[.25,.5,.75,1,.25,.5,.75,1,.25,.5,.75,1],uv=[0,0,1,0,0,1];
 const jpeg=decode64(JPEG),size=(152+jpeg.length+3)&~3;
 const binary=new ArrayBuffer(size),dv=new DataView(binary);
 [...pos,...nor,...colors,...uv].forEach((v,i)=>dv.setFloat32(i*4,v,true));
 [0,1,2].forEach((v,i)=>dv.setUint16(144+i*2,v,true));
 new Uint8Array(binary).set(jpeg,152);
 const attr={POSITION:0,NORMAL:1,TEXCOORD_0:3};
 if(['legacy','both','plain','badUv','badImage','external','badRange'].includes(mode))attr.COLOR_0=2;
 if(['fixed','both','customplain'].includes(mode))attr._FORGE_COLOR=2;
 const tex=!['plain','customplain'].includes(mode);
 const doc={asset:{version:'2.0'},scene:0,scenes:[{nodes:[0]}],nodes:[{mesh:0}],buffers:[{byteLength:size}],bufferViews:[[0,36],[36,36],[72,48],[120,24],[144,6],[152,jpeg.length]].map(([byteOffset,byteLength])=>({buffer:0,byteOffset,byteLength})),accessors:[['VEC3',5126,3],['VEC3',5126,3],['VEC4',5126,3],['VEC2',5126,3],['SCALAR',5123,3]].map(([type,componentType,count],bufferView)=>({type,componentType,count,bufferView})),meshes:[{primitives:[{attributes:attr,indices:4,material:0}]}],materials:[{pbrMetallicRoughness:tex?{baseColorTexture:{index:0}}:{}}],textures:tex?[{source:0}]:[],images:tex?[{bufferView:5,mimeType:'image/jpeg'}]:[]};
 if(mode==='badUv')dv.setFloat32(120,2,true);
 if(mode==='badImage')new Uint8Array(binary)[152]=0;
 if(mode==='external')doc.images[0]={uri:'https://example.com/image.jpg'};
 if(mode==='badRange')doc.bufferViews[5].byteLength=size;
 let json=JSON.stringify(doc);json+=' '.repeat((4-json.length%4)%4);
 const out=new ArrayBuffer(28+json.length+size),d=new DataView(out),u=new Uint8Array(out);
 d.setUint32(0,0x46546c67,true);d.setUint32(4,2,true);d.setUint32(8,out.byteLength,true);d.setUint32(12,json.length,true);d.setUint32(16,0x4e4f534a,true);
 u.set(Array.from(json,ch=>ch.charCodeAt(0)),20);d.setUint32(20+json.length,size,true);d.setUint32(24+json.length,0x004e4942,true);u.set(new Uint8Array(binary),28+json.length);return out;
}
for(const mode of ['fixed','legacy','plain']){const g=parse(fixture(mode)).geometry;assert.deepEqual(g.c,[.25,.5,.75,.25,.5,.75,.25,.5,.75]);if(mode==='plain')assert.equal(g.texture,undefined);else{assert.equal(g.texture.jpeg,JPEG);assert.deepEqual(g.texture.uv,[0,0,1,0,0,1]);}console.log('PASS',mode)}
for(const mode of ['both','missing','customplain','badUv','badImage','external','badRange']){assert.throws(()=>parse(fixture(mode)),undefined,mode);console.log('PASS reject',mode)}
console.log('10/10 parser-only tests passed');
