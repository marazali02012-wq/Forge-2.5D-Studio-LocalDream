"""Trial: bounded edge transitions over independently verified existing GLB colors."""
from pathlib import Path
import hashlib,json,struct,sys
import cv2,numpy as np
from PIL import Image
from prior import read,arr,silhouette,depth_image,S

def color(j,b,k):
 a=j["accessors"][k]; v=j["bufferViews"][a["bufferView"]]
 n={"VEC3":3,"VEC4":4}[a["type"]]; tp={5121:"u1",5123:"<u2",5126:"<f4"}[a["componentType"]]
 z=np.dtype(tp); s=np.ndarray((a["count"],n),dtype=z,buffer=b,
     offset=v.get("byteOffset",0)+a.get("byteOffset",0),strides=(v.get("byteStride",n*z.itemsize),z.itemsize)).astype(np.float32)
 if a["normalized"] if "normalized" in a else False:s/=np.iinfo(z).max
 if n==4: assert np.array_equal(s[:,3],np.ones(len(s)))
 return s[:,:3].copy()

def emit(src,out,c):
 j,b=read(src); p=j["meshes"][0]["primitives"][0]; attrs=p["attributes"]
 off=len(b);assert off%4==0;c=np.asarray(c,dtype="<f4");combined=b+c.tobytes()
 j["bufferViews"].append(dict(buffer=0,byteOffset=off,byteLength=c.nbytes,target=34962))
 j["accessors"].append(dict(bufferView=len(j["bufferViews"])-1,componentType=5126,count=len(c),type="VEC3"))
 attrs["COLOR_0"]=len(j["accessors"])-1;j["buffers"][0]["byteLength"]=len(combined)
 js=json.dumps(j,separators=(",",":")).encode();js+=b" "*((-len(js))%4)
 blob=struct.pack("<4sIIII",b"glTF",2,28+len(js)+len(combined),len(js),0x4E4F534A)+js+struct.pack("<II",len(combined),0x004E4942)+combined
 out.write_bytes(blob);jj,bb=read(out);assert bb[:len(b)]==b
 assert np.array_equal(c,color(jj,bb,jj["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]))
 return hashlib.sha256(blob).hexdigest()

def smoothstep(x):
 x=np.clip(x,0,1);return x*x*(3-2*x)

def experiment(src,photo,out):
 j,b=read(src);p=j["meshes"][0]["primitives"][0];at=p["attributes"]
 xyz=arr(j,b,at["POSITION"])[:,[1,2,0]];nor=arr(j,b,at["NORMAL"])[:,[1,2,0]]
 f=arr(j,b,p["indices"]).reshape(-1,3)
 existing=color(j,b,at["COLOR_0"])
 rgba=Image.open(photo).convert("RGBA");rgba.thumbnail((S-12,S-12),Image.Resampling.LANCZOS)
 dst=Image.new("RGBA",(S,S));dst.paste(rgba,((S-rgba.width)//2,(S-rgba.height)//2))
 pix=np.array(dst);vis=pix[:,:,3]>=180
 if int(vis.sum())<100:return {"status":"mask_rejected","painted":0}
 y,x=np.nonzero(vis);lo=np.array([x.min(),y.min()]);hi=np.array([x.max(),y.max()])
 xy=np.column_stack((xyz[:,0],-xyz[:,1]));xl=xy.min(0);xh=xy.max(0);s0=(lo+hi)*.5
 pxy=(xy-(xl+xh)*.5)*min((hi-lo)/(xh-xl))+s0
 mask0=silhouette(pxy,f)
 best=(-1,None)
 for fac in (.92,.96,1.,1.04,1.08):
  m=cv2.getRotationMatrix2D(tuple(s0.astype(float)),0.,fac)
  for dx in (-5,0,5):
   for dy in (-5,0,5):
    t=m.copy();t[:,2]+=[dx,dy]
    a=cv2.warpAffine(mask0.astype(np.uint8),t,(S,S),flags=cv2.INTER_NEAREST)>0
    iou=float((a&vis).sum()/(a|vis).sum())
    if iou>best[0]:best=iou,t
 report={"status":"registration_rejected","iou":best[0],"guard":.83,"painted":0}
 if best[0]<.83:return report
 uv=pxy@best[1][:,:2].T+best[1][:,2];z=depth_image(uv,xyz[:,2],f)
 z=cv2.dilate(np.where(np.isfinite(z),z,-9999).astype('float32'),np.ones((3,3),np.uint8))
 ix,iy=np.rint(uv).astype(int).T;x=ix.clip(0,S-1);y=iy.clip(0,S-1)
 inside=cv2.erode(vis.astype(np.uint8),np.ones((5,5),np.uint8)).astype(bool)
 paint=(ix==x)&(iy==y)&inside[y,x]&(z[y,x]>-9000)&(xyz[:,2]>=z[y,x]-.022)&(nor[:,2]>.4)
 # Only use vertices already passing the previous photo visibility gate.
 if paint.sum()<50:return report|{"status":"coverage_rejected"}
 rgb=pix[y,x,:3].astype(np.float32)/255;rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
 edges=np.unique(np.sort(np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[0,2]])),axis=1),axis=0)
 aa,bb=edges.T;cross=paint[aa]^paint[bb]; ring=np.zeros(len(xyz),bool)
 ring[aa[cross]]=paint[aa[cross]];ring[bb[cross]]=paint[bb[cross]]
 edges2=(ring[aa]&paint[bb])|(ring[bb]&paint[aa]); second=np.zeros(len(xyz),bool)
 second[aa[edges2]]=paint[aa[edges2]];second[bb[edges2]]=paint[bb[edges2]];second&=~ring
 core=paint&~ring&~second
 hard=np.where(paint[:,None],rgb,existing).astype(np.float32)
 def make(level):
  weight=paint.astype(np.float32)
  if level==1:weight[ring]=.7
  if level==2:weight[ring]=.55;weight[second]=.84
  val=(existing*(1-weight[:,None])+rgb*weight[:,None]).astype(np.float32)
  assert np.array_equal(val[core],hard[core])
  assert np.array_equal(val[~paint],existing[~paint])
  return val
 def metrics(c):
  g=np.linalg.norm(c[aa]-c[bb],axis=1);around=(ring|second)[aa]|(ring|second)[bb]
  return {"crossing_median":float(np.median(g[cross])),"crossing_p95":float(np.percentile(g[cross],95)),"near_boundary_p95":float(np.percentile(g[around],95))}
 report.update(status="candidate",vertices=len(xyz),painted=int(paint.sum()),ring=int(ring.sum()),second=int(second.sum()),core=int(core.sum()),back_exact=True,unpainted_exact=True,variants={})
 for k,c in (("hard",hard),("one",make(1)),("two",make(2))):
  out_path=out.parent/(out.name+"-"+k+".glb")
  mm=metrics(c);mm["sha256"]=emit(src,out_path,c);report["variants"][k]=mm
 return report

if __name__=="__main__":
 s,p,o=map(Path,sys.argv[1:]);r=experiment(s,p,o);o.with_suffix('.json').write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r))
