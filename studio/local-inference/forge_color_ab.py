"""Compare existing linear COLOR_0, sRGB decode and bounded photo projection on real GLBs.
Predicted alpha is input; reference alpha only evaluates. Orthographic unlit diagnostic, not beauty render.
"""
import argparse,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import trimesh
from scipy.ndimage import distance_transform_edt

def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def srgb(c):return np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)
def pose(v,yaw,pitch):
    t,p=np.radians([yaw,pitch]);x=v[:,0]*np.cos(t)+v[:,2]*np.sin(t);z=-v[:,0]*np.sin(t)+v[:,2]*np.cos(t)
    return np.stack([x,v[:,1]*np.cos(p)-z*np.sin(p),v[:,1]*np.sin(p)+z*np.cos(p)],1)
def map_pixels(v,mask):
    y,x=np.nonzero(mask);lo,hi=v[:,:2].min(0),v[:,:2].max(0);s=(y.max()-y.min())/max(hi[1]-lo[1],1e-9)
    return np.stack([(x.min()+x.max())/2+(v[:,0]-(lo[0]+hi[0])/2)*s,y.min()+(hi[1]-v[:,1])*s],1)
def raster(v,f,pix,shape):
    h,w=shape;z=np.full(shape,-np.inf);idx=np.full(shape,-1,np.int32);weights=np.zeros((*shape,3),np.float32)
    for i,face in enumerate(f):
        q=pix[face];x0=max(0,int(np.floor(q[:,0].min())));x1=min(w-1,int(np.ceil(q[:,0].max())));y0=max(0,int(np.floor(q[:,1].min())));y1=min(h-1,int(np.ceil(q[:,1].max())))
        if x1<x0 or y1<y0:continue
        a,b,c=q;den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-9:continue
        yy,xx=np.ogrid[y0:y1+1,x0:x1+1];u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den;vv=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den;ww=1-u-vv
        depth=u*v[face[0],2]+vv*v[face[1],2]+ww*v[face[2],2];sl=np.s_[y0:y1+1,x0:x1+1];take=(u>=-1e-6)&(vv>=-1e-6)&(ww>=-1e-6)&(depth>z[sl]);z[sl][take]=depth[take];idx[sl][take]=i;weights[sl][take]=np.stack([u,vv,ww],-1)[take]
    return idx,weights,z

def render(f,colors,idx,weights):
    ok=idx>=0;out=np.zeros((*idx.shape,3));out[ok]=srgb((colors[f[idx[ok]]]*weights[ok,:,None]).sum(1));return out

def tile(rgb,mask):
    a=np.full(rgb.shape,.16);a[mask]=rgb[mask];return Image.fromarray(np.rint(np.clip(a,0,1)*255).astype(np.uint8))

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};sheets=[]
    for obj in ('chair','flamingo'):
      d=root/(obj+'-gradient');ref=Image.open(d/'truth.png').convert('L');rgb=Image.open(d/'input.png').convert('RGB');rgb.thumbnail((256,256));ref=np.asarray(ref.resize(rgb.size,Image.Resampling.NEAREST))>=128;rgb=np.asarray(rgb)/255
      for engine in ('fast','quality'):
        start=time.monotonic();case=d/(engine+'-model');data=trimesh.load(case/'model.glb',force='mesh',process=False);v=np.asarray(data.vertices);f=np.asarray(data.faces);base=np.asarray(data.visual.vertex_colors)[:,:3]/255
        mask=np.asarray(Image.open(d/(engine+'.png')).getchannel('A').resize((rgb.shape[1],rgb.shape[0])))>=128;pitch=json.loads((case/'orientation.json').read_text())['pitch'];p=pose(v,0,pitch);xy=map_pixels(p,mask);idx,w,z=raster(p,f,xy,mask.shape);rendered=idx>=0
        overlap=rendered&ref;valid=overlap&(distance_transform_edt(ref)>2);assert valid.any()
        # gamma hypothesis and bounded visible-vertex photo transfer; don't recolour hidden surfaces.
        dec=lin(base);projected=base.copy();xx=np.clip(np.rint(xy[:,0]).astype(int),0,mask.shape[1]-1);yy=np.clip(np.rint(xy[:,1]).astype(int),0,mask.shape[0]-1)
        near=np.isfinite(z[yy,xx])&(p[:,2]>=z[yy,xx]-.015*np.ptp(p[:,2]));inside=distance_transform_edt(mask)[yy,xx]>2;trusted=near&inside
        # Visible sample only, 80% photo blend; no quality gate is bypassed.
        projected[trusted]=.2*base[trusted]+.8*lin(rgb[yy[trusted],xx[trusted]])
        colors={'base':base,'gamma':dec,'photo':projected};imgs={n:render(f,c,idx,w) for n,c in colors.items()}
        iou=float((rendered&ref).sum()/(rendered|ref).sum());metrics={n:float(np.abs(im[valid]-rgb[valid]).mean()) for n,im in imgs.items()}
        # Reproject candidate colours to rear view; original geometry untouched.
        back=pose(v,180,pitch);bidx,bw,_=raster(back,f,map_pixels(back,mask),mask.shape)
        sheet=Image.new('RGB',(rgb.shape[1]*4,rgb.shape[0]*2+44),(32,35,42));draw=ImageDraw.Draw(sheet);draw.text((5,4),obj+' / '+engine+'; IoU %.3f; visible %.1f%%'%(iou,100*trusted.mean()),fill='white')
        for j,(name,im) in enumerate([('source',rgb),*imgs.items()]):
            sheet.paste(tile(im,ref if j==0 else rendered),(j*rgb.shape[1],20));draw.text((j*rgb.shape[1]+3,rgb.shape[0]+21),name+(' %.3f'%metrics[name] if j else ''),fill='white')
        for j,(name,c) in enumerate(colors.items(),1):sheet.paste(tile(render(f,c,bidx,bw),bidx>=0),(j*rgb.shape[1],rgb.shape[0]+44))
        sheets.append(sheet);report[obj+'-'+engine]={'silhouette_iou':iou,'trusted_share':float(trusted.mean()),'front_rgb_mae':metrics,'seconds':time.monotonic()-start,'vertices':len(v),'faces':len(f),'geometry_changed':False}
    sheet=Image.new('RGB',(max(s.width for s in sheets),sum(s.height for s in sheets)),(32,35,42));y=0
    for s in sheets:sheet.paste(s,(0,y));y+=s.height
    sheet.save(out/'views.png');(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
