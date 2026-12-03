from pathlib import Path
import json,sys
import numpy as np
import trimesh
from PIL import Image,ImageDraw
from scipy.ndimage import binary_dilation
from optics import raster,get_spherical_cameras,png

def info(mesh,o,rr):
    light=np.array([.58,-.34,.75]);light/=np.linalg.norm(light)
    v=.34+.54*(mesh.vertex_normals@light).clip(0,1)
    p,m=raster(mesh.vertices,mesh.faces,np.repeat(v[:,None],3,1),o,rr)
    return p[:,:,:3],m

def run(d):
    o,rr=get_spherical_cameras(4,0.,1.9,40.,128,128)
    rows=[];w,h=230,221;canvas=Image.new("RGB",(4*w,6*h+35),"#222732");dr=ImageDraw.Draw(canvas)
    for c,name in enumerate(("Native reference","Stock 25/128","Local phase","Difference (cyan + magenta -)")):dr.text((c*w+7,8),name,fill="white")
    ix=0
    for name in ("flamingo","iso_house"):
        p=d/name;ref=d/"reference"/name
        stock=trimesh.load(p/"generated.glb",force="scene",process=False).to_geometry()
        trial=trimesh.load(p/"local.glb",force="scene",process=False).to_geometry()
        for i in (0,1,2):
            native=np.array(Image.open(ref/f"{i}-native.png").convert("RGB"))
            foreground=native.min(2)<222
            rng=np.where(foreground)[0]
            ycut=int(rng.min()+.61*(rng.max()-rng.min()));lower=np.arange(128)[:,None]>=ycut
            legs=foreground&lower
            orig,sm=info(stock,o[i,0,0].numpy(),rr[i].numpy())
            out,tm=info(trial,o[i,0,0].numpy(),rr[i].numpy())
            s,dil=binary_dilation(sm),binary_dilation(tm)
            added=(dil&legs&~s).sum();lost=(s&legs&~dil).sum()
            def f(m):
                return [round(float((foreground&m).sum()/(m|foreground).sum()),7),
                        int((binary_dilation(m)&legs).sum())]
            rows.append({"subject":name,"view":i*90,"lower_reference_pixels":int(legs.sum()),
                         "stock_iou_and_lower_hit":f(sm),"local_iou_and_lower_hit":f(tm),
                         "lower_new_hits":int(added),"lower_lost_hits":int(lost),
                         "upper_projection_xor_pixels":int(((tm^sm)&~lower).sum())})
            delta=(orig*255).astype(np.uint8)
            delta[tm&~sm]=[14,194,238];delta[sm&~tm]=[234,32,155]
            png(p/f"{i}-stock.png",orig);png(p/f"{i}-local.png",out)
            Image.fromarray(delta).save(p/f"{i}-difference.png")
            for c,im in enumerate((Image.fromarray(native),Image.open(p/f"{i}-stock.png"),Image.open(p/f"{i}-local.png"),Image.fromarray(delta))):
                canvas.paste(im.resize((209,192),Image.Resampling.NEAREST),(c*w+9,ix*h+31))
                dr.text((c*w+8,ix*h+226),f"{name} {i*90} deg",fill="white")
            ix+=1
    (d/"ray-results.json").write_text(json.dumps(rows,indent=2)+"\n");canvas.save(d/"Forge_F01_Yerel_Izgara.jpg",quality=94)

if __name__=="__main__":run(Path(sys.argv[1]))
