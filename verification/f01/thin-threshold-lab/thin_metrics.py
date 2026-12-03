"""Matched-camera neutral GLB renders and fixed native silhouette probes."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_dilation
import trimesh
from optics import raster,get_spherical_cameras,png

def get_mesh(p):
    m=trimesh.load(p,force="scene",process=False).to_geometry()
    assert m.visual.kind=="vertex"
    return m

def parts(m):
    return sorted(m.split(only_watertight=False),key=lambda v:v.area,reverse=True)

def neutral(m):
    l=np.array([.58,-.34,.75]);l=l/np.linalg.norm(l)
    intensity=.24+.65*(m.vertex_normals@l).clip(0,1)
    return np.stack([intensity*.97,intensity*.985,intensity],axis=-1)

def iou(a,b):
    return float(np.count_nonzero(a&b)/max(1,np.count_nonzero(a|b)))

def main(d,previous):
    s=[]; tree={}
    o,r=get_spherical_cameras(4,0.,1.9,40.,128,128)
    h,w=226,234
    sheet=Image.new("RGB",(4*w,6*h+30),"#252735");draw=ImageDraw.Draw(sheet)
    for j,l in enumerate(("Native TripoSR","Stock 25","Candidate 20","Candidate 30")):
        draw.text((j*w+8,8),l,fill="white")
    row=0
    for name in ("flamingo","iso_house"):
        meshes={k:get_mesh(d/name/f"{k}.glb") for k in (25,20,30)}
        regions={}
        for k,m in meshes.items():
            pieces=parts(m);main=pieces[0]
            tree[f"{name}/{k}"]={"components":len(pieces),"main_surface_pct":float(main.area/m.area*100),
                          "triangles":len(m.faces),"vertices":len(m.vertices),"closed":bool(m.is_watertight),
                          "main_bottom_z":float(main.bounds[0,2]),"full_bottom_z":float(m.bounds[0,2]),
                          "main_bounds":main.bounds.tolist(),"bytes":(d/name/f"{k}.glb").stat().st_size}
        for view in (0,1,2):
            native=np.asarray(Image.open(previous/name/f"{view}-native.png").convert("RGB"))
            fg=native.min(axis=2)<204
            y=np.where(fg)[0]; separator=round(int(y.min())+.60*(int(y.max())-int(y.min())))
            lower=(np.arange(native.shape[0])>=separator)[:,None]
            leg=fg&lower
            if leg.sum()<20:raise ValueError("Low region has no reference silhouette")
            np.savez_compressed(d/name/f"{view}-regions.npz",foreground=fg,lower=lower)
            variants={}
            image=Image.fromarray(native).resize((213,199),Image.Resampling.NEAREST)
            sheet.paste(image,(10,row*h+27));draw.text((9,row*h+228),f"{name} {view*90} deg",fill="white")
            for i,(k,m) in enumerate(meshes.items(),1):
                origin,ray=o[view,0,0].numpy(),r[view].numpy()
                p,mask=raster(m.vertices,m.faces,neutral(m),origin,ray)
                if name=="flamingo":
                    mainmesh=parts(m)[0]
                    _,dom=raster(mainmesh.vertices,mainmesh.faces,np.repeat([[.5,.5,.5]],len(mainmesh.vertices),axis=0),origin,ray)
                else:dom=mask
                # Same native-leg reference and one-pixel tolerance in all candidates.
                hit=binary_dilation(mask,iterations=1)
                mainhit=binary_dilation(dom,iterations=1)
                outside=mask&lower&~binary_dilation(fg,iterations=1)
                variants[k]=mask
                s.append({"subject":name,"view_deg":90*view,"threshold":k,
                          "native_iou":round(iou(mask,fg),6),"above_leg_iou":round(iou(mask&~lower,fg&~lower),6),
                          "lower_ref_pixels":int(leg.sum()),"lower_recall":round(float((hit&leg).sum()/leg.sum()),6),
                          "main_lower_recall":round(float((mainhit&leg).sum()/leg.sum()),6),
                          "lower_false_pixels":int(outside.sum()),"row_cut":separator})
                png(d/name/f"{view}-{k}-neutral.png",p[:,:,:3])
                im=Image.open(d/name/f"{view}-{k}-neutral.png").resize((213,199),Image.Resampling.NEAREST)
                sheet.paste(im,(i*w+10,row*h+27));draw.text((i*w+9,row*h+228),f"{name} {view*90} deg",fill="white")
            row+=1
    (d/"geometry.json").write_text(json.dumps(tree,indent=2)+"\n")
    (d/"rays.json").write_text(json.dumps(s,indent=2)+"\n")
    sheet.save(d/"Forge_F01_Ince_Geometri.jpg",quality=94)

if __name__=="__main__":main(*(Path(p) for p in sys.argv[1:]))
