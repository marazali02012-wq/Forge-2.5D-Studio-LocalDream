"""Change only mesh isosurface level; reuse the actual input's 128 scene code."""
from pathlib import Path
import hashlib,json,os,sys,time,inspect
import torch
from PIL import Image,ImageOps
import cpu_probe as c
CONFIG={
    "iso_house":("b6063cbbc55b9aa4a4785ddbfcd13ca86fb07eca5a4ea7f9dda5eebcf7c17765","b5b46b919e6a2f1ae6fedf1162389a51d4f14c2e56ac9c5d2c9e2d4013529e57"),
    "flamingo":("962d39dc6f1673e1c1d5a747e01325682ecf3df45f31fc3e5191f18bc5aa1274","761a6f94fde183294807fe0ed2e1f304ae0c1ff99edaea7d25744682d3cb11cc"),
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("Unpinned/offline production core")
    torch.set_num_threads(4)
    m=c.load_model(os.environ["FORGE_MODEL_PATH"])
    extract=m.extract_mesh
    if inspect.signature(extract).parameters["threshold"].default!=25.0:
        raise ValueError("Default mesh threshold changed")
    for k,(photohash,basehash) in CONFIG.items():
        src=d/"source"/(k+".png")
        if sha(src)!=photohash:raise ValueError("Fixture provenance changed")
        g=d/k;g.mkdir();request=g/"source.png"
        with Image.open(src) as im:
            im=ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((768,768))
            im.save(request)
        captured=[]
        def retain(z,*args,**kwargs):
            captured.append(z.detach())
            return extract(z,*args,**kwargs)
        m.extract_mesh=retain
        c.generate(g,request,128,False)
        m.extract_mesh=extract
        if len(captured)!=1 or sha(g/"generated.glb")!=basehash:
            raise ValueError("Control GLB not archived exact")
        (g/"generated.glb").rename(g/"25.glb")
        stats={"25":{"sha256":basehash,"archive_exact":True}}
        for t in (20,30):
            start=time.monotonic()
            with torch.inference_mode():mesh=extract(captured[0],True,resolution=128,threshold=t)[0]
            if mesh.is_watertight and mesh.volume<0:mesh.invert()
            p=g/(str(t)+".glb")
            mesh.export(p,include_normals=True)
            stats[str(t)]={"sha256":sha(p),"vertices":len(mesh.vertices),"triangles":len(mesh.faces),
                           "watertight":bool(mesh.is_watertight),"seconds":time.monotonic()-start,"bytes":p.stat().st_size}
        (g/"extraction.json").write_text(json.dumps(stats,indent=2)+"\n")
        print(k,json.dumps(stats),flush=True)
if __name__=="__main__":run(Path(sys.argv[1]))
