"""Experimental geometry calculated entirely from the original model density."""
from pathlib import Path
import json,sys,os,hashlib
import numpy as np,torch,trimesh
from PIL import Image,ImageOps
import cpu_probe as c
from tsr.utils import scale_tensor
from warp_math import phase_nodes,mapped_vertices,HIGH
CASES={
    "flamingo":("962d39dc6f1673e1c1d5a747e01325682ecf3df45f31fc3e5191f18bc5aa1274","761a6f94fde183294807fe0ed2e1f304ae0c1ff99edaea7d25744682d3cb11cc"),
    "iso_house":("b6063cbbc55b9aa4a4785ddbfcd13ca86fb07eca5a4ea7f9dda5eebcf7c17765","b5b46b919e6a2f1ae6fedf1162389a51d4f14c2e56ac9c5d2c9e2d4013529e57"),
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def tris(m):
    a=np.asarray(m.triangles)
    keep=(a[:,:,2]>(HIGH+.035)).all(axis=1)
    return {tuple(sorted(map(tuple,v))) for v in a[keep].round(6)}
def info(m,p):
    pieces=m.split(only_watertight=False)
    return {"vertices":len(m.vertices),"tris":len(m.faces),"components":len(pieces),"bytes":p.stat().st_size,
            "main_bottom":float(max(pieces,key=lambda q:q.area).bounds[0,2]),"closed":bool(m.is_watertight),
            "sha256":sha(p)}
def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("pinned offline CPU required")
    torch.set_num_threads(4)
    model=c.load_model(os.environ["FORGE_MODEL_PATH"])
    extract=model.extract_mesh
    rows={}
    for name,(ip,control) in CASES.items():
        g=d/name;g.mkdir();photo=d/"reference"/"source"/(name+".png")
        assert sha(photo)==ip
        with Image.open(photo) as im:
            im=ImageOps.exif_transpose(im).convert("RGBA");im.thumbnail((768,768));im.save(g/"input.png")
        keep=[]
        def cap(z,*a,**kw):
            keep.append(z.detach()[0])
            return extract(z,*a,**kw)
        model.extract_mesh=cap
        c.generate(g,g/"input.png",128,False)
        model.extract_mesh=extract
        p=g/"generated.glb";assert sha(p)==sha(d/"reference"/name/"generated.glb")==control
        z=keep.pop();h=model.isosurface_helper
        assert h.resolution==128 and h.points_range==(0,1)
        rad=float(model.renderer.cfg.radius)
        z1,w,progress=phase_nodes(rad,128)
        grid=scale_tensor(h.grid_vertices,h.points_range,(-rad,rad))
        ws=torch.from_numpy(w).repeat(128*128)
        assert torch.allclose(grid[:128,2],torch.from_numpy(z1),atol=2e-7,rtol=0)
        wgrid=grid+float(progress)*ws[:,None]
        with torch.inference_mode():
            den=model.renderer.query_triplane(model.decoder,wgrid,z)["density_act"].reshape(-1)
            vol=den.reshape(128,128,128)
            edge=torch.stack((vol[0].max(),vol[-1].max(),vol[:,0].max(),vol[:,-1].max(),vol[:,:,0].max(),vol[:,:,-1].max()))
            if float(edge.max())>=25:raise ValueError("clipped threshold surface")
            v,f=h(-(den-25))
            v=scale_tensor(v,h.points_range,(-rad,rad)).numpy()
            warped=mapped_vertices(v,rad,128)
            color=model.renderer.query_triplane(model.decoder,torch.from_numpy(warped),z)["color"]
        cand=trimesh.Trimesh(warped,f.numpy(),vertex_colors=color.numpy())
        if cand.is_watertight and cand.volume<0:cand.invert()
        q=g/"local.glb";cand.export(q,include_normals=True)
        a=trimesh.load(p,force="scene",process=False).to_geometry()
        b=trimesh.load(q,force="scene",process=False).to_geometry()
        P,Q=tris(a),tris(b)
        rows[name]={"stock":info(a,p),"local":info(b,q),"node_offset":float(progress),"edge_max":float(edge.max()),
                    "protected_triangles_before":len(P),"protected_triangles_after":len(Q),
                    "protected_triangle_sets_match_1e6":P==Q}
        (d/"progress.json").write_text(json.dumps(rows,indent=2)+"\n")
    (d/"mesh-results.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":run(Path(sys.argv[1]))
