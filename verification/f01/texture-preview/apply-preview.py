"""Apply the experimental original-file texture preview to the pinned R70.34 editor."""
import argparse, hashlib
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("source",type=Path)
p.add_argument("target",type=Path)
a=p.parse_args()
raw=a.source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115"
s=raw.decode()
def replace_once(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new,1)

replace_once("function parseForgeAiGLB(ab){","function parseForgeAiGLB(ab, previewOriginal=false){")
replace_once("const texturedForge=!!(mat?.pbrMetallicRoughness?.baseColorTexture&&p.attributes.TEXCOORD_0!==undefined&&p.attributes.COLOR_0!==undefined);",'''const baseTexture=mat?.pbrMetallicRoughness?.baseColorTexture;
 const originalTexture=!!(previewOriginal&&baseTexture&&p.attributes.TEXCOORD_0!==undefined);
 const texturedForge=!!(baseTexture&&p.attributes.TEXCOORD_0!==undefined&&p.attributes.COLOR_0!==undefined);
 if(originalTexture){
  const t=j.textures?.[0], image=j.images?.[0], view=j.bufferViews?.[image?.bufferView];
  const off=view?.byteOffset??0, len=view?.byteLength;
  if(j.extensionsUsed?.length||mat.pbrMetallicRoughness.metallicRoughnessTexture||baseTexture.index!==0||(baseTexture.texCoord??0)!==0||baseTexture.extensions||j.textures?.length!==1||t?.source!==0||t.extensions||j.images?.length!==1||image?.uri!==undefined||image?.mimeType!=='image/jpeg'||view?.buffer!==0||!Number.isSafeInteger(off)||!Number.isSafeInteger(len)||off<0||len<11||off+len>j.buffers[0].byteLength)fail('Yalnız tek gömülü JPEG doku önizlenebilir');
  const start=bin+off,end=start+len;let q=start+2, dims=null;
  if(d.getUint16(start)!==0xffd8)fail('JPEG doku geçersiz');
  while(q+4<=end&&d.getUint8(q)===255){
   const code=d.getUint8(q+1);if(code===255){q++;continue}
   const size=d.getUint16(q+2);if(size<2||q+2+size>end||code===0xda||code===0xd9)break;
   if([0xc0,0xc1,0xc2].includes(code)&&size>=8){dims=[d.getUint16(q+5),d.getUint16(q+7)];break}
   q+=2+size;
  }
  if(!dims||dims.some(x=>x<1||x>4096)||dims[0]*dims[1]>8e6)fail('JPEG doku ölçüsü geçersiz');
 }''')
replace_once("baseColorTexture&&!texturedForge||","baseColorTexture&&!texturedForge&&!originalTexture||")
replace_once("const n={SCALAR:1,VEC3:3,VEC4:4}[a.type],size=","const n={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type],size=")
replace_once("const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(let i=0;i<a.v.length;i++)",'''if(originalTexture){
  const uv=read(p.attributes.TEXCOORD_0,['VEC2'],[5126],75000);
  if(uv.count!==a.count||uv.v.some(x=>Math.abs(x)>32))fail('Doku koordinatları geçersiz');
 }
 const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(let i=0;i<a.v.length;i++)''')
replace_once("if(!validAiGeometry(geometry))fail('GLB geometri sınırı');return {type:'aiMesh'", "if(!validAiGeometry(geometry))fail('GLB geometri sınırı');if(originalTexture)return {originalTexture:true};return {type:'aiMesh'")
replace_once("const p=parseForgeAiGLB(await f.arrayBuffer());if(!confirm('Mevcut modeli GLB ile değiştir? Önce projeni kaydet.'))",'''const data=await f.arrayBuffer(),p=parseForgeAiGLB(data,true);if(p.originalTexture){openAnimated(new Blob([data],{type:'model/gltf-binary'}),true);return}if(!confirm('Mevcut modeli GLB ile değiştir? Önce projeni kaydet.'))''')
replace_once("if(f.size>8e6)throw Error('GLB en fazla 8 MB');showForgeAI(orientRawTripo(parseForgeAiGLB(await f.arrayBuffer())))","""if(f.size>8e6)throw Error('GLB en fazla 8 MB');const data=await f.arrayBuffer(),p=parseForgeAiGLB(data,true);if(p.originalTexture)openAnimated(new Blob([data],{type:'model/gltf-binary'}),true,true);else showForgeAI(orientRawTripo(p))""")
replace_once("function openAnimated(blob) {","function openAnimated(blob, originalTexture=false, rawTripo=false) {")
replace_once("  if (rigUrl) URL.revokeObjectURL(rigUrl);\n  rigUrl = URL.createObjectURL(blob);",'''  if (rigUrl) URL.revokeObjectURL(rigUrl);
  const save=document.getElementById('saveRig'), status=document.getElementById('rigStatus');
  save.download=originalTexture?'Forge_Dokulu_Orijinal.glb':'Forge_Animasyon.glb';
  save.textContent=originalTexture?'Orijinal dokulu GLB indir':'GLB indir';
  status.textContent=originalTexture?'Dokulu önizleme · Düzenlenmez. İndirme orijinal dosyayı korur.':'';
  rigClip.hidden=originalTexture;
  rigView.orientation=rawTripo?'-90deg -90deg 0deg':'0deg 0deg 0deg';
  rigView.alt=originalTexture?'Orijinal dokulu model':'Animasyonlu 3B model';
  rigUrl = URL.createObjectURL(blob);''')
replace_once("rigView.pause(); rigView.removeAttribute('src'); URL.revokeObjectURL(rigUrl); rigUrl=null;","rigView.pause(); rigView.removeAttribute('src'); document.getElementById('saveRig').removeAttribute('href'); URL.revokeObjectURL(rigUrl); rigUrl=null;")
a.target.write_bytes(s.encode())
