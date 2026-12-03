"""Two licensed detail-focused photos, staged mask => native => 128/160 mesh."""
from pathlib import Path
import os,sys,time,hashlib,json
import numpy as np
from PIL import Image,ImageOps
import torch,trimesh
import cpu_probe as c
from tsr.utils import get_spherical_cameras,remove_background
from optics import raster,png
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("Pinned lab runtime required")
    torch.set_num_threads(4)
    m=c.load_model(os.environ["FORGE_MODEL_PATH"]);extract=m.extract_mesh
    records={}
    o,r=get_spherical_cameras(8,5.,1.9,40.,224,224)
    cameras=[(0,"photo-side"),(1,"oblique"),(2,"left"),(4,"rear"),(6,"right")]
    # meshes at 128 and 160 from exactly the same scene code, no output substitution
    for case,oid in (("warrior",197033),("mercury",205648)):
        p=d/case;p.mkdir();src=d/"source"/(case+".jpg")
        item=json.loads((d/"source"/(case+".metadata.json")).read_text())
        assert item["objectID"]==oid and item["isPublicDomain"] is True
        with Image.open(src) as raw:
            input=ImageOps.exif_transpose(raw).convert("RGBA");input.thumbnail((768,768));input.save(p/"request.png")
        cut=remove_background(input,c.mask_session());cut.save(p/"mask-rgba.png")
        bg=Image.new("RGBA",cut.size,(128,128,128,255));bg.alpha_composite(cut);bg.convert("RGB").save(p/"masked.png")
        captured=[]
        def cap(z,*a,**kw):
            captured.append(z.detach())
            return extract(z,*a,**kw)
        m.extract_mesh=cap
        c.generate(p,p/"request.png",128,False)
        m.extract_mesh=extract
        z=captured.pop()
        st=p/"generated.glb";st.rename(p/"128.glb")
        with torch.inference_mode():
            t=time.monotonic();candidate=extract(z,True,resolution=160,threshold=25)[0];elapsed=time.monotonic()-t
        if candidate.is_watertight and candidate.volume<0:candidate.invert()
        candidate.export(p/"160.glb",include_normals=True)
        meshes={k:trimesh.load(p/f"{k}.glb",force="scene",process=False).to_geometry() for k in (128,160)}
        records[case]={"photo_sha256":sha(src),"image_size":list(input.size),"object_url":item["objectURL"],"credit":item["creditLine"],
            "resolution_max_trials":[128,160],"extraction160_seconds":elapsed, "models":{}}
        for k,v in meshes.items():
            records[case]["models"][str(k)]={"vertices":len(v.vertices),"triangles":len(v.faces),"bytes":(p/f"{k}.glb").stat().st_size,
                                            "closed":bool(v.is_watertight),"components":len(v.split(only_watertight=False)),"sha256":sha(p/f"{k}.glb"),
                                            "has_uv":v.visual.kind=="texture"}
        viewrows=[]
        for i,l in cameras:
            with torch.inference_mode():native=m.renderer(m.decoder,z[0],o[i],r[i]).numpy()
            png(p/f"{l}-native.png",native)
            fg=native.min(2)<.90
            for k,v in meshes.items():
                rr,mask=raster(v.vertices,v.faces,v.visual.vertex_colors[:,:3]/255.,o[i,0,0].numpy(),r[i].numpy())
                # Both GLBs use identical linear-to-display handling for the diagnostic, not a shipped change.
                # Decode at vertices then encode after interpolation to compare against native PNG.
                from optics import enc
                png(p/f"{l}-{k}.png",enc(rr[:,:,3:]))
                viewrows.append({"angle":l,"resolution":k,"native_silhouette_iou":float((mask&fg).sum()/(mask|fg).sum())})
        records[case]["angles"]=viewrows
        (d/"progress.json").write_text(json.dumps(records,indent=2)+"\n")
    (d/"results.json").write_text(json.dumps(records,indent=2)+"\n")
if __name__=="__main__":run(Path(sys.argv[1]))
