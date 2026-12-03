const forgeTexForm=$('forgeTexTransform'), forgeTexSave=$('forgeTexSave');
const forgeTexFields=['forgeTexX','forgeTexY','forgeTexZ','forgeTexYaw','forgeTexScale'];
const forgeTexIdentity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
const forgeTexRaw=[0,0,1,0,1,0,0,0,0,1,0,0,0,0,0,1];
let forgeTexSource=null, forgeTexEditedUrl=null;
function forgeTexValidMatrix(m){
 if(!Array.isArray(m)||m.length!==16||m.some(v=>!Number.isFinite(v)||Math.abs(v)>64))return false;
 if(m[3]!==0||m[7]!==0||m[11]!==0||m[15]!==1)return false;
 const a=m.slice(0,3),b=m.slice(4,7),c=m.slice(8,11),dot=(v,w)=>v.reduce((s,x,i)=>s+x*w[i],0), n=dot(a,a), tol=1e-7*Math.max(1,n);
 if(n<.01||n>256||Math.abs(dot(b,b)-n)>tol||Math.abs(dot(c,c)-n)>tol||Math.abs(dot(a,b))>tol||Math.abs(dot(a,c))>tol||Math.abs(dot(b,c))>tol)return false;
 return dot([a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],c)>0;
}
function forgeTexMul(a,b){
 return Array.from({length:16},(_,i)=>{const k=i>>2,r=i&3;return a[r]*b[k*4]+a[r+4]*b[k*4+1]+a[r+8]*b[k*4+2]+a[r+12]*b[k*4+3]});
}
function forgeTexExport(data, rawTripo, xyzYawScale){
 const [x,y,z,a,s]=xyzYawScale;
 if(!xyzYawScale.every(Number.isFinite)||[x,y,z].some(v=>Math.abs(v)>10)||Math.abs(a)>360||s<.25||s>4)throw Error('Dönüşüm sınır dışında');
 const d=new DataView(data), n=d.getUint32(12,true), metadata=JSON.parse(new TextDecoder().decode(new Uint8Array(data,20,n))), binary=new Uint8Array(data,20+n);
 const node=metadata.nodes.find(n=>n.mesh===0);
 if(rawTripo&&node.matrix)throw Error('Düzenlenmiş dosyayı normal GLB olarak aç');
 const t=a*Math.PI/180, c=Math.cos(t)*s, q=Math.sin(t)*s;
 const edit=[c,0,-q,0,0,s,0,0,q,0,c,0,x,y,z,1];
 node.matrix=forgeTexMul(edit,node.matrix||(rawTripo?forgeTexRaw:forgeTexIdentity));
 if(!forgeTexValidMatrix(node.matrix))throw Error('Birleşik dönüşüm sınır dışında');
 const json=new TextEncoder().encode(JSON.stringify(metadata)), aligned=Math.ceil(json.length/4)*4;
 const out=new Uint8Array(20+aligned+binary.length),v=new DataView(out.buffer);
 v.setUint32(0,0x46546c67,true);v.setUint32(4,2,true);v.setUint32(8,out.length,true);v.setUint32(12,aligned,true);v.setUint32(16,0x4e4f534a,true);
 out.fill(32,20,20+aligned);out.set(json,20);out.set(binary,20+aligned);
 parseForgeAiGLB(out.buffer,true);
 return out;
}
function forgeTexDropEdit(){
 if(forgeTexEditedUrl)URL.revokeObjectURL(forgeTexEditedUrl);
 forgeTexEditedUrl=null;forgeTexSave.hidden=true;forgeTexSave.removeAttribute('href');
}
forgeTexForm.addEventListener('input',()=>{forgeTexSave.hidden=true});
$('forgeTexApply').onclick=async()=>{
 const context=forgeTexSource,btn=$('forgeTexApply'),status=$('rigStatus');if(!context)return;
 btn.disabled=true;
 try{
  const data=await context.blob.arrayBuffer();
  if(context!==forgeTexSource)return;
  const bytes=forgeTexExport(data,context.rawTripo,forgeTexFields.map(id=>$(id).valueAsNumber));
  const next=URL.createObjectURL(new Blob([bytes],{type:'model/gltf-binary'}));
  const previous=forgeTexEditedUrl;forgeTexEditedUrl=next;
  rigView.orientation='0deg 0deg 0deg';rigView.src=next;rigView.jumpCameraToGoal();
  if(previous)URL.revokeObjectURL(previous);
  forgeTexSave.href=next;forgeTexSave.hidden=false;
  status.textContent='Dönüşüm uygulandı; doku korundu.';
 }catch(e){forgeTexSave.hidden=true;status.textContent=e.message}
 finally{btn.disabled=false}
};
