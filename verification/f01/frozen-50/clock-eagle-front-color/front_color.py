"""Offline experiment: geometry-preserving, visibility/registration-guarded front color."""
from pathlib import Path
import hashlib,json,struct,sys
import numpy as np
from PIL import Image
import cv2
S=280
def read(path):
 raw=path.read_bytes(); assert raw[:4]==b'glTF'
 jl=struct.unpack_from('<I',raw,12)[0]; j=json.loads(raw[20:20+jl]); b=raw[jl+28:]
 return j,b
def arr(j,b,i):
 x=j['accessors'][i];v=j['bufferViews'][x['bufferView']]
 n={'VEC3':3,'SCALAR':1}[x['type']];t={5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[x['componentType']]
 return np.ndarray((x['count'],n),dtype=np.dtype(t),buffer=b,offset=v.get('byteOffset',0)+x.get('byteOffset',0),strides=(v.get('byteStride',n*np.dtype(t).itemsize),np.dtype(t).itemsize)).copy()
def silhouette(xy,f):
 dest=np.zeros((S,S),np.uint8)
 pix=np.rint(xy).astype('int32')
 for tri in pix[f]:cv2.fillConvexPoly(dest,tri,1)
 return dest>0
def depth_image(pix,z,f):
 d=np.full((S,S),-np.inf,dtype=np.float32)
 for tri in f:
  a,b,c=pix[tri]; zz=z[tri]
  low=np.maximum(np.floor(np.minimum(np.minimum(a,b),c)).astype(int),0)
  high=np.minimum(np.ceil(np.maximum(np.maximum(a,b),c)).astype(int),S-1)
  if np.any(high<low):continue
  x,y=np.meshgrid(np.arange(low[0],high[0]+1),np.arange(low[1],high[1]+1))
  u=b-a;v=c-a;det=u[0]*v[1]-u[1]*v[0]
  if abs(det)<1e-9:continue
  s=((x-a[0])*v[1]-(y-a[1])*v[0])/det
  t=(u[0]*(y-a[1])-u[1]*(x-a[0]))/det
  hit=(s>=-.0001)&(t>=-.0001)&(s+t<=1.0001)
  val=zz[0]+s*(zz[1]-zz[0])+t*(zz[2]-zz[0])
  d[y[hit],x[hit]]=np.maximum(d[y[hit],x[hit]],val[hit])
 return d
def main(src,photo,out):
 j,b=read(src);p=j['meshes'][0]['primitives'][0];a=p['attributes'];assert 'COLOR_0' not in a
 xyz=arr(j,b,a['POSITION']); n=arr(j,b,a['NORMAL']); f=arr(j,b,p['indices']).reshape(-1,3)
 rgba=Image.open(photo).convert('RGBA'); rgba.thumbnail((S-12,S-12),Image.Resampling.LANCZOS)
 src_rgba=Image.new("RGBA",(S,S));src_rgba.paste(rgba,((S-rgba.width)//2,(S-rgba.height)//2))
 pix=np.array(src_rgba); vis=pix[:,:,3]>=180
 if int(vis.sum())<100:return {"status":"mask_rejected","opaque_pixels":int(vis.sum()),"painted":0}
 ys,xs=np.nonzero(vis);lo=np.array([xs.min(),ys.min()]);hi=np.array([xs.max(),ys.max()])
 xy=np.column_stack((xyz[:,0],-xyz[:,1])); xl=xy.min(0);xh=xy.max(0)
 # Use the bounding box as one reproducible registration, then tune in a narrow measured range.
 fit=min((hi-lo)/(xh-xl)); s0=(lo+hi)*.5; x0=(xl+xh)*.5
 initial=(xy-x0)*fit+s0; mask0=silhouette(initial,f)
 best=(-1,None,None)
 for fac in (0.92,0.96,1.,1.04,1.08):
  mat=cv2.getRotationMatrix2D(tuple(s0.astype(float)),0.,fac)
  for dx in (-5,0,5):
   for dy in (-5,0,5):
    tr=mat.copy();tr[:,2]+=[dx,dy]
    mask=cv2.warpAffine(mask0.astype(np.uint8),tr,(S,S),flags=cv2.INTER_NEAREST)>0
    iou=float((mask&vis).sum()/(mask|vis).sum())
    if iou>best[0]:best=iou,tr,(fac,dx,dy)
 state={"iou":best[0],"guard":0.83,"fit":list(best[2]),"vertices":len(xyz),"painted":0,"status":"registration_rejected"}
 if best[0]<state["guard"]:return state
 uv=initial@best[1][:,:2].T+best[1][:,2]; depth=depth_image(uv,xyz[:,2],f)
 dep=cv2.dilate(np.where(np.isfinite(depth),depth,-9999.).astype('float32'),np.ones((3,3),np.uint8))
 ix,iy=np.rint(uv).astype(int).T
 x=np.clip(ix,0,S-1); y=np.clip(iy,0,S-1)
 inside=cv2.erode(vis.astype(np.uint8),np.ones((5,5),np.uint8)).astype(bool)
 gate=(ix==x)&(iy==y)&inside[y,x]&(dep[y,x]>-9000)&(xyz[:,2]>=dep[y,x]-.022)&(n[:,2]>.4)
 # Preserve unobserved surfaces neutral instead of guessing.
 rgb=pix[y,x,:3].astype(np.float32)/255
 linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
 colors=np.ones((len(xyz),3),dtype='<f4');colors[gate]=linear[gate]
 state.update(painted=int(gate.sum()),status="candidate",back_changed=int(np.count_nonzero(gate&(n[:,2]<0))))
 assert state['back_changed']==0 and state['painted']>50
 oldbin=b;off=len(b);assert off%4==0
 b+=colors.tobytes();j['bufferViews'].append(dict(buffer=0,byteOffset=off,byteLength=colors.nbytes,target=34962))
 j['accessors'].append(dict(bufferView=len(j['bufferViews'])-1,componentType=5126,count=len(colors),type="VEC3"))
 a['COLOR_0']=len(j['accessors'])-1;j['buffers'][0]['byteLength']=len(b)
 js=json.dumps(j,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
 raw=struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(b),len(js),0x4E4F534A)+js+struct.pack('<II',len(b),0x004E4942)+b
 out.write_bytes(raw);jj,bb=read(out)
 assert bb[:len(oldbin)]==oldbin
 pp=jj['meshes'][0]['primitives'][0]
 for k in ('POSITION','NORMAL'):assert np.array_equal(arr(jj,bb,pp['attributes'][k]),arr(j,oldbin,a[k]))
 assert np.array_equal(arr(jj,bb,pp['indices']),arr(j,oldbin,p['indices']))
 state["geometry_bin_exact"]=True;state["sha256"]=hashlib.sha256(raw).hexdigest()
 return state
if __name__=="__main__":
 src,ref,out=map(Path,sys.argv[1:]); r=main(src,ref,out);out.with_suffix('.json').write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r))
