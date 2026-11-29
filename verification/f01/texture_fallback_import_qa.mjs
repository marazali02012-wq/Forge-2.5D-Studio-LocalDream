import fs from 'node:fs';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';

// Parser-only QA: synthetic GLB envelope; image data is intentionally not decoded.
// No browser rendering, texture validation or real model acceptance is claimed.
const source=fs.readFileSync(fileURLToPath(new URL('../../studio/cloud-ai/ai_import_patch.mjs',import.meta.url)),'utf8');
const rt=JSON.parse(source.match(/const runtime=("(?:\\.|[^"\\])*");/)[1]);
const parser=rt.slice(0,rt.indexOf("$('forgeAiImport')"));
const valid=source.match(/function validAiGeometry\(g\)\{.*?\}\\nfunction validPart/)[0].split("\\n")[0];
const parse=new Function('TextDecoder',valid+'\n'+parser+'\nreturn parseForgeAiGLB;')(TextDecoder);
function fixture(mode){
 const pos=[0,0,0,1,0,0,0,1,0],nor=[0,0,1,0,0,1,0,0,1],colors=[.25,.5,.75,1,.25,.5,.75,1,.25,.5,.75,1],uv=[0,0,1,0,0,1];
 const binary=new ArrayBuffer(160),dv=new DataView(binary);
 [...pos,...nor,...colors,...uv].forEach((v,i)=>dv.setFloat32(i*4,v,true));
 [0,1,2].forEach((v,i)=>dv.setUint16(144+i*2,v,true));
 const attr={POSITION:0,NORMAL:1,TEXCOORD_0:3};
 if(['legacy','both','plain'].includes(mode))attr.COLOR_0=2;
 if(['fixed','both','customplain'].includes(mode))attr._FORGE_COLOR=2;
 const tex=!['plain','customplain'].includes(mode);
 const doc={asset:{version:'2.0'},scene:0,scenes:[{nodes:[0]}],nodes:[{mesh:0}],buffers:[{byteLength:160}],bufferViews:[[0,36],[36,36],[72,48],[120,24],[144,6]].map(([byteOffset,byteLength])=>({buffer:0,byteOffset,byteLength})),accessors:[['VEC3',5126,3],['VEC3',5126,3],['VEC4',5126,3],['VEC2',5126,3],['SCALAR',5123,3]].map(([type,componentType,count],bufferView)=>({type,componentType,count,bufferView})),meshes:[{primitives:[{attributes:attr,indices:4,material:0}]}],materials:[{pbrMetallicRoughness:tex?{baseColorTexture:{index:0}}:{}}],textures:tex?[{source:0}]:[],images:tex?[{bufferView:4,mimeType:'image/jpeg'}]:[]};
 let json=JSON.stringify(doc);json+=' '.repeat((4-json.length%4)%4);
 const out=new ArrayBuffer(28+json.length+160),d=new DataView(out),u=new Uint8Array(out);
 d.setUint32(0,0x46546c67,true);d.setUint32(4,2,true);d.setUint32(8,out.byteLength,true);d.setUint32(12,json.length,true);d.setUint32(16,0x4e4f534a,true);
 u.set(new TextEncoder().encode(json),20);d.setUint32(20+json.length,160,true);d.setUint32(24+json.length,0x004e4942,true);u.set(new Uint8Array(binary),28+json.length);return out;
}
for(const mode of ['fixed','legacy','plain']){
 const result=parse(fixture(mode));
 assert.deepEqual(result.geometry.c,[.25,.5,.75,.25,.5,.75,.25,.5,.75],mode);
 console.log('PASS',mode);
}
for(const mode of ['both','missing','customplain']){
 assert.throws(()=>parse(fixture(mode)),undefined,mode);
 console.log('PASS reject',mode);
}
console.log('6/6 parser-only tests passed');
