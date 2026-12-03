"""Audit grid bracketing and half-voxel phase at fixed TripoSR threshold/resolution."""
from pathlib import Path
import sys,os,hashlib,json,time
import numpy as np
from PIL import Image,ImageOps
from scipy.ndimage import binary_dilation
import torch,trimesh
import cpu_probe as c
from tsr.utils import get_spherical_cameras,scale_tensor,rays_intersect_bbox
from optics import raster,png

def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("Pinned production core required")
    torch.set_num_threads(4)
    model=c.load_model(os.environ["FORGE_MODEL_PATH"])
    extract=model.extract_mesh
    stock={
      "flamingo":("962d39dc6f1673e1c1d5a747e01325682ecf3df45f31fc3e5191f18bc5aa1274","761a6f94fde183294807fe0ed2e1f304ae0c1ff99edaea7d25744682d3cb11cc"),
      "iso_house":("b6063cbbc55b9aa4a4785ddbfcd13ca86fb07eca5a4ea7f9dda5eebcf7c17765","b5b46b919e6a2f1ae6fedf1162389a51d4f14c2e56ac9c5d2c9e2d4013529e57"),
    }
    o,r=get_spherical_cameras(4,0.,1.9,40.,128,128)
    field=[]; metrics=[]; summaries={}
    for name,(photo_hash,digest) in stock.items():
        case=d/name;case.mkdir()
        inp=d/"reference"/"source"/(name+".png")
        assert sha(inp)==photo_hash
        src=case/"request.png"
        with Image.open(inp) as im:
            im=ImageOps.exif_transpose(im).convert("RGBA");im.thumbnail((768,768));im.save(src)
        codes=[]
        def retain(z,*a,**kw):
            codes.append(z.detach()[0])
            return extract(z,*a,**kw)
        model.extract_mesh=retain
        c.generate(case,src,128,False)
        model.extract_mesh=extract
        glb=case/"generated.glb"
        assert sha(glb)==sha(d/"reference"/name/"generated.glb")==digest
        z=codes.pop()
        h=model.isosurface_helper
        rad=float(model.renderer.cfg.radius)
        step=2*rad/(h.resolution-1)
        assert h.resolution==128 and h.points_range==(0,1)
        def query(x):
            with torch.inference_mode():
                return model.renderer.query_triplane(model.decoder,x,z)["density_act"].reshape(-1)
        def mesh(path):
            return trimesh.load(path,force="scene",process=False).to_geometry()
        def neutral(m):
            v=np.array([.58,-.34,.75]);v=v/np.linalg.norm(v)
            n=.34+.54*(m.vertex_normals@v).clip(0,1)
            return np.repeat(n[:,None],3,axis=1)
        a=mesh(glb)
        # Precompute the fixed diagnostic mask from the stock GEOMETRY and
        # archived true native PNG before making a candidate.
        observed={}
        for i in (0,1,2):
            before,mask=raster(a.vertices,a.faces,neutral(a),o[i,0,0].numpy(),r[i].numpy())
            native=np.asarray(Image.open(d/"reference"/name/f"{i}-native.png").convert("RGB"))
            fg=(native.min(2)<222)
            yy=np.where(fg)[0];cut=int(yy.min()+.61*(yy.max()-yy.min()))
            leg=fg&(np.arange(128)>=cut)[:,None]
            miss=leg & ~binary_dilation(mask,iterations=1)
            hit=leg & mask
            observed[i]=(fg,leg,miss,hit,mask)
            png(case/f"{i}-stock.png",before[:,:,:3])
            overlay=native.copy();overlay[miss]=[245,24,190];overlay[hit]=np.rint(.6*overlay[hit]+.4*np.array([0,225,130])).astype(np.uint8)
            Image.fromarray(overlay).save(case/f"{i}-probe-mask.png")
        shifts=torch.full((3,),step*.5,dtype=torch.float32)
        for i,(fg,leg,miss,hit,mask) in observed.items():
            if name!="flamingo":continue
            for label,which in (("missing",miss),("hit",hit)):
                indices=np.argwhere(which)
                if not len(indices):continue
                rng=np.random.default_rng(2307+i)
                if len(indices)>80:indices=indices[np.sort(rng.choice(len(indices),80,replace=False))]
                y,x=indices.T
                oo,rr=o[i,y,x],r[i,y,x]
                near,far,valid=rays_intersect_bbox(oo,rr,model.renderer.cfg.radius)
                data=indices[valid.numpy()]
                oo,rr,near,far=oo[valid],rr[valid],near[valid,0],far[valid,0]
                if len(oo)==0:continue
                mix=torch.linspace(0,1,769)
                p=oo[:,None,:]+rr[:,None,:]*(near[:,None]*(1-mix)+far[:,None]*mix)[...,None]
                grid=query(p.reshape(-1,3)).reshape(len(oo),len(mix))
                peak,k=grid.max(1);x=p[torch.arange(len(oo)),k]
                corners=torch.tensor([[a,b,c] for a in (0.,1.) for b in (0.,1.) for c in (0.,1.)])
                def adjacent(s):
                    g=torch.floor((x+rad-s)/step).clamp(0,126)
                    q=(g[:,None,:]+corners)*step-rad+s
                    return query(q.reshape(-1,3)).reshape(len(x),8).max(1).values
                s0=adjacent(torch.zeros(3));s1=adjacent(shifts)
                counts={"n":len(oo),"peak_gt25":int((peak>25).sum()),
                        "peak_gt25_stock_corners_le25":int(((peak>25)&(s0<=25)).sum()),
                        "peak_gt25_shift_corners_gt25_with_stock_le25":int(((peak>25)&(s0<=25)&(s1>25)).sum()),
                        "peak_median":float(peak.median()),"stock_corner_median":float(s0.median()),
                        "shift_corner_median":float(s1.median()),"ray_total_in_mask":int(which.sum())}
                field.append({"view":i*90,"group":label,**counts})
                (case/f"{i}-{label}-samples.json").write_text(json.dumps([
                  {"y":int(coords[0]),"x":int(coords[1]),"ray_peak":float(v),"stock_corner_max":float(b),"shift_corner_max":float(t)}
                  for coords,v,b,t in zip(data,peak,s0,s1)],indent=2)+"\n")
        # Uniform translation of sample lattice; preserve the world origin of
        # output vertices explicitly. Guard every boundary against clipping.
        start=time.monotonic()
        world=scale_tensor(h.grid_vertices,h.points_range,(-rad,rad))+shifts
        density=query(world); v3=density.reshape(128,128,128)
        edge=torch.stack((v3[0].max(),v3[-1].max(),v3[:,0].max(),v3[:,-1].max(),v3[:,:,0].max(),v3[:,:,-1].max()))
        if float(edge.max())>=25:
            summaries[name]={"shift_rejected":"boundary has threshold crossing", "max_boundary_density":float(edge.max())}
            continue
        v,f=h(-(density-25.0));v=scale_tensor(v,h.points_range,(-rad,rad))+shifts
        with torch.inference_mode():color=model.renderer.query_triplane(model.decoder,v,z)["color"]
        b=trimesh.Trimesh(v.numpy(),f.numpy(),vertex_colors=color.numpy())
        if b.is_watertight and b.volume<0:b.invert()
        p=case/"phase.glb";b.export(p,include_normals=True)
        def stats(m,p):
            parts=m.split(only_watertight=False)
            main=max(parts,key=lambda x:x.area)
            return {"vertices":len(m.vertices),"triangles":len(m.faces),"bytes":p.stat().st_size,
              "components":len(parts),"main_bottom_z":float(main.bounds[0,2]),"closed":bool(m.is_watertight),"sha256":sha(p)}
        summaries[name]={"stock":stats(a,glb),"shift":stats(b,p),"physical_shift_each_axis":float(shifts[0]),
                         "max_boundary_density":float(edge.max()),"candidate_seconds":time.monotonic()-start}
        for i,(fg,leg,miss,hit,mask) in observed.items():
            after,phase=raster(b.vertices,b.faces,neutral(b),o[i,0,0].numpy(),r[i].numpy())
            png(case/f"{i}-phase.png",after[:,:,:3])
            def m(x):
                dmask=binary_dilation(x,iterations=1)
                return {"iou":float((x&fg).sum()/max(1,(x|fg).sum())),
                        "lower_recall":float((dmask&leg).sum()/max(1,leg.sum())),
                        "previous_gap_hits":int((dmask&miss).sum()),
                        "lower_removed":int((binary_dilation(mask)&leg&~dmask).sum())}
            metrics.append({"subject":name,"view":i*90,"missing_native_lower_pixels":int(miss.sum()),"stock":m(mask),"phase":m(phase)})
        report={"field":field,"meshes":summaries,"views":metrics}
        (d/"progress.json").write_text(json.dumps(report,indent=2)+"\n")
    (d/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":run(Path(sys.argv[1]))
