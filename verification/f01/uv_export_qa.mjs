import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
// Small deterministic regression, not a real-model visual test.
const ctx={Uint8Array,Uint16Array,Float32Array,DataView,TextEncoder,atob};
vm.createContext(ctx);vm.runInContext(fs.readFileSync(new URL('../../studio/cloud-ai/forge_uv_export.js',import.meta.url),'utf8'),ctx);
const jpeg="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAIDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAT/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAABf/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/ALQDoV//2Q==";
const part={type:'aiMesh',color:'#ffffff',s:[1,1,1],r:[0,0,0],t:[0,0,0],geometry:{v:[0,0,0,1,0,0,0,1,0],n:[0,0,1,0,0,1,0,0,1],c:[.4,.5,.6,.4,.5,.6,.4,.5,.6],i:[0,1,2],texture:{uv:[0,0,1,0,0,1],jpeg,factor:[1,1,1]}}};
function parse(bytes){const buf=Buffer.from(bytes),n=buf.readUInt32LE(12),j=JSON.parse(buf.subarray(20,20+n));assert.equal(buf.readUInt32LE(8),buf.length);return {j,bin:buf.subarray(28+n)}}
function read(x,k){const a=x.j.accessors[k],v=x.j.bufferViews[a.bufferView];return x.bin.subarray(v.byteOffset,v.byteOffset+v.byteLength)}
const x=parse(ctx.forgeExportTextured(part)),p=x.j.meshes[0].primitives[0];
assert.equal(p.attributes.COLOR_0,undefined);assert.ok(p.attributes._FORGE_COLOR!==undefined);assert.equal(x.j.materials[0].pbrMetallicRoughness.baseColorTexture.index,0);
assert.deepEqual(read(x,p.attributes.TEXCOORD_0),Buffer.from(new Float32Array(part.geometry.texture.uv).buffer));
const view=x.j.bufferViews[x.j.images[0].bufferView];assert.deepEqual(x.bin.subarray(view.byteOffset,view.byteOffset+view.byteLength),Buffer.from(jpeg,'base64'));
assert.deepEqual(read(x,p.indices),Buffer.from(new Uint16Array([0,1,2]).buffer));
const m=parse(ctx.forgeExportTextured({...part,mirror:true}));assert.deepEqual(read(m,p.indices),Buffer.from(new Uint16Array([0,2,1]).buffer));
const y=parse(ctx.forgeExportTextured({...part,t:[1,2,3]}));assert.equal(read(y,p.attributes.POSITION).readFloatLE(4),2);
assert.throws(()=>ctx.forgeExportTextured({...part,color:'#ff0000'}));
assert.throws(()=>ctx.forgeExportTextured({...part,geometry:{...part.geometry,texture:{...part.geometry.texture,uv:[3]}}}));
assert.throws(()=>ctx.forgeExportTextured({...part,geometry:{...part.geometry,texture:{...part.geometry.texture,jpeg:'AAAA'}}}));
console.log('9/9 texture export regression checks passed');
