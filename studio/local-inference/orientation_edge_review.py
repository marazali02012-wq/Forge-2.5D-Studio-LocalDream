"""Experimental edge-based front/back diagnostic. Never edits input GLBs.
Only single-mesh vertex-colored files; not an automatic orientation or quality certificate.
"""
import argparse,json,time
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageOps
from scipy.ndimage import distance_transform_edt,gaussian_filter,sobel
from numba import njit

@njit
def raster(v,f,xy,c,h,w):
    z=np.full((h,w),-1e20)
    im=np.zeros((h,w,3));hit=np.zeros((h,w),np.bool_)
    for i in range(len(f)):
        a,b,d=f[i];ax,ay=xy[a];bx,by=xy[b];cx,cy=xy[d]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-9:continue
        for y in range(max(0,int(np.floor(min(ay,by,cy)))),min(h-1,int(np.ceil(max(ay,by,cy))))+1):
            for x in range(max(0,int(np.floor(min(ax,bx,cx)))),min(w-1,int(np.ceil(max(ax,bx,cx))))+1):
                u=((by-cy)*(x-cx)+(cx-bx)*(y-cy))/den
                t=((cy-ay)*(x-cx)+(ax-cx)*(y-cy))/den;q=1-u-t
                if min(u,t,q)<-1e-6:continue
                zz=u*v[a,2]+t*v[b,2]+q*v[d,2]
                if zz>z[y,x]:
                    z[y,x]=zz;hit[y,x]=True
                    for k in range(3):im[y,x,k]=u*c[a,k]+t*c[b,k]+q*c[d,k]
    return im,hit

def srgb(c):
    return np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)

def view(v,f,c,mask,yaw,pitch):
    t,p=np.radians([yaw,pitch])
    x=v[:,0]*np.cos(t)+v[:,2]*np.sin(t);z=-v[:,0]*np.sin(t)+v[:,2]*np.cos(t)
    q=np.stack([x,v[:,1]*np.cos(p)-z*np.sin(p),v[:,1]*np.sin(p)+z*np.cos(p)],1)
    yy,xx=np.nonzero(mask);lo,hi=q[:,:2].min(0),q[:,:2].max(0)
    s=(yy.max()-yy.min())/max(hi[1]-lo[1],1e-9)
    xy=np.stack([(xx.min()+xx.max())/2+(q[:,0]-(lo[0]+hi[0])/2)*s,yy.min()+(hi[1]-q[:,1])*s],1)
    return raster(q,f,xy,c,*mask.shape)

def tile(rgb,mask):
    a=np.full(rgb.shape,.13);a[mask]=rgb[mask]
    return Image.fromarray(np.uint8(np.clip(a,0,1)*255))

def compare(model,image):
    start=time.monotonic()
    source=Image.open(image)
    if source.mode!='RGBA':raise ValueError('reviewed RGBA image required')
    if source.width*source.height>12_000_000:raise ValueError('image too large')
    n=192
    inp=np.asarray(ImageOps.pad(source,(n,n),method=Image.Resampling.BICUBIC,color=(0,0,0,0)))
    rgb=inp[:,:,:3]/255.;mask=inp[:,:,3]>=128
    if not .01<mask.mean()<.95:raise ValueError('invalid alpha')
    interior=distance_transform_edt(mask)>2
    mesh=trimesh.load(model,force='mesh',process=False)
    if mesh.visual.kind!='vertex':raise ValueError('vertex colors required')
    v=np.asarray(mesh.vertices,dtype=np.float64);f=np.asarray(mesh.faces,dtype=np.int64)
    if len(f)==0 or len(f)>200000 or not np.isfinite(v).all():raise ValueError('invalid or oversized mesh')
    c=np.asarray(mesh.visual.vertex_colors)[:,:3]/255.
    poses=[];images={}
    for yaw in (0,90,180,270):
        for pitch in (0,10,20,30,40):
            im,hit=view(v,f,c,mask,yaw,pitch)
            iou=(mask&hit).sum()/max(1,(mask|hit).sum())
            images[yaw,pitch]=(im,hit);poses.append({'yaw':yaw,'pitch':pitch,'iou':float(iou)})
    best=max(poses,key=lambda p:p['iou'])
    front=max((p for p in poses if p['yaw']==0),key=lambda p:p['iou'])
    base=best if best['iou']-front['iou']>=.05 else front
    opp=max((p for p in poses if p['yaw']==(base['yaw']+180)%360),key=lambda p:p['iou'])
    a,ah=images[base['yaw'],base['pitch']];b,bh=images[opp['yaw'],opp['pitch']]
    common=interior&ah&bh;safe=distance_transform_edt(common)>3
    coverage=float(common.sum()/max(1,interior.sum()))
    edges=[];delta=[];improvement=[];gate=False
    if common.any() and safe.any():
        ma=[float(abs(rgb[common]-x[common]).mean()) for x in (a,b,srgb(a),srgb(b))]
        improvement=[ma[0]-ma[1],ma[2]-ma[3]]
        def edge_corr(im):
            l=gaussian_filter(im@np.array([.2126,.7152,.0722]),1.)
            r=gaussian_filter(rgb@np.array([.2126,.7152,.0722]),1.)
            A=np.stack([sobel(l,0),sobel(l,1)],-1)[safe].ravel()
            B=np.stack([sobel(r,0),sobel(r,1)],-1)[safe].ravel()
            return float(A@B/max(np.linalg.norm(A)*np.linalg.norm(B),1e-12))
        edges=[edge_corr(x) for x in (a,b,srgb(a),srgb(b))]
        delta=[edges[1]-edges[0],edges[3]-edges[2]]
        gate=base['iou']>=.65 and opp['iou']>=base['iou']-.05 and coverage>=.65 and min(delta)>=.12 and min(edges[1],edges[3])>=.20 and min(improvement)>=0
    chosen=opp if gate else base
    row={'baseline':base,'opposite':opp,'shared_interior_coverage':coverage,'edge_correlations_raw_and_srgb':edges,'edge_improvement':delta,'color_improvement':improvement,'candidate_flip':bool(gate),'selected':chosen,'geometry_changed':False,'quality_approved':False,'physical_android':False,'seconds':time.monotonic()-start}
    sheet=Image.new('RGB',(n*4,n+38),(31,33,39));d=ImageDraw.Draw(sheet)
    d.text((4,3),('candidate flip' if gate else 'keep baseline')+f' | shared {coverage:.2f}',fill='white')
    d.text((4,18),'source / silhouette / opposite / selected',fill='white')
    for k,(img,m) in enumerate([(rgb,mask),(srgb(a),ah),(srgb(b),bh),(srgb(b),bh) if gate else (srgb(a),ah)]):
        sheet.paste(tile(img,m),(k*n,38))
    return row,sheet

def main():
    p=argparse.ArgumentParser();p.add_argument('model',type=Path);p.add_argument('image',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    if a.out.exists():raise ValueError('output exists')
    row,sheet=compare(a.model,a.image);a.out.mkdir(parents=True)
    (a.out/'orientation-edge-review.json').write_text(json.dumps(row,indent=2))
    sheet.save(a.out/'orientation-edge-review.png')
    print(json.dumps(row))
if __name__=='__main__':main()
