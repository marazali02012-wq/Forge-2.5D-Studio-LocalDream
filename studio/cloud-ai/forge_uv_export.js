// Single textured AI mesh, indexed export. No silent fallback to a colour-only GLB.
function forgeExportTextured(p){
 const g=p?.geometry,t=g?.texture,fail=()=>{throw Error('Dokulu GLB: tek geçerli beyaz AI model gerekli')};
 if(p?.type!=='aiMesh'||p.color?.toLowerCase()!=='#ffffff'||!t||!Array.isArray(t.factor)||t.factor.length!==3||!t.factor.every(x=>x===1))fail();
 const good=(a,len,min,max)=>Array.isArray(a)&&a.length===len&&a.every(x=>Number.isFinite(x)&&x>=min&&x<=max);
 if(!good(p.t,3,-10,10)||!good(p.r,3,-360,360)||!good(p.s,3,.02,10)||!Array.isArray(g.v)||g.v.length%3)fail();
 const count=g.v.length/3;if(count<3||count>30000||!good(g.v,count*3,-5,5)||!good(g.n,count*3,-1.001,1.001)||!good(g.c,count*3,0,1)||!good(t.uv,count*2,0,1)||!Array.isArray(g.i)||g.i.length<3||g.i.length>450000||g.i.length%3||g.i.some(x=>!Number.isInteger(x)||x<0||x>=count))fail();
 if(typeof t.jpeg!=='string'||t.jpeg.length>5400000)fail();const image=Uint8Array.from(atob(t.jpeg),c=>c.charCodeAt(0));if(image.length<4||image.length>4000000||image[0]!==255||image[1]!==216||image[image.length-2]!==255||image[image.length-1]!==217)fail();
 const pos=new Float32Array(count*3),nor=new Float32Array(count*3),uv=new Float32Array(t.uv),col=new Float32Array(g.c),idx=new Uint16Array(g.i),min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 const [a,b,c]=p.r.map(x=>x*Math.PI/180),sx=Math.sin(a),cx=Math.cos(a),sy=Math.sin(b),cy=Math.cos(b),sz=Math.sin(c),cz=Math.cos(c),flip=p.mirror?-1:1;
 function rot(x,y,z){[y,z]=[y*cx-z*sx,y*sx+z*cx];[x,z]=[x*cy+z*sy,-x*sy+z*cy];return [x*cz-y*sz,x*sz+y*cz,z]}
 for(let i=0;i<count;i++){let j=i*3,q=rot(flip*g.v[j]*p.s[0],g.v[j+1]*p.s[1],g.v[j+2]*p.s[2]),n=rot(flip*g.n[j]/p.s[0],g.n[j+1]/p.s[1],g.n[j+2]/p.s[2]),l=Math.hypot(...n);if(l<1e-6)fail();for(let k=0;k<3;k++){pos[j+k]=q[k]+p.t[k];nor[j+k]=n[k]/l;min[k]=Math.min(min[k],pos[j+k]);max[k]=Math.max(max[k],pos[j+k])}}
 if(p.mirror)for(let i=0;i<idx.length;i+=3)[idx[i+1],idx[i+2]]=[idx[i+2],idx[i+1]];
 const chunks=[pos,nor,col,uv,idx,image],views=[];let size=0;for(let i=0;i<chunks.length;i++){const v={buffer:0,byteOffset:size,byteLength:chunks[i].byteLength};if(i<5)v.target=i===4?34963:34962;views.push(v);size=(size+v.byteLength+3)&~3}
 const accessors=[0,1,2,3,4].map(i=>({bufferView:i,componentType:i===4?5123:5126,count:i===4?idx.length:count,type:i===4?'SCALAR':i===3?'VEC2':'VEC3',...(i===0?{min,max}:{})}));
 const doc={asset:{version:'2.0',generator:'Forge UV export'},scene:0,scenes:[{nodes:[0]}],nodes:[{mesh:0}],meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,_FORGE_COLOR:2,TEXCOORD_0:3},indices:4,material:0,mode:4}]}],materials:[{doubleSided:true,pbrMetallicRoughness:{baseColorTexture:{index:0},metallicFactor:0,roughnessFactor:.8}}],textures:[{source:0,sampler:0}],samplers:[{magFilter:9729,minFilter:9987,wrapS:33071,wrapT:33071}],images:[{bufferView:5,mimeType:'image/jpeg'}],buffers:[{byteLength:size}],bufferViews:views,accessors};
 let json=JSON.stringify(doc);json+=' '.repeat((4-json.length%4)%4);const bytes=new TextEncoder().encode(json),out=new Uint8Array(28+bytes.length+size),d=new DataView(out.buffer);if(out.length>8000000)fail();d.setUint32(0,0x46546c67,true);d.setUint32(4,2,true);d.setUint32(8,out.length,true);d.setUint32(12,bytes.length,true);d.setUint32(16,0x4e4f534a,true);out.set(bytes,20);d.setUint32(20+bytes.length,size,true);d.setUint32(24+bytes.length,0x004e4942,true);const bin=28+bytes.length;
 for(let i=0;i<chunks.length;i++){const o=bin+views[i].byteOffset,arr=chunks[i];if(i===5)out.set(arr,o);else for(let j=0;j<arr.length;j++)if(i===4)d.setUint16(o+j*2,arr[j],true);else d.setFloat32(o+j*4,arr[j],true)}return out;
}
