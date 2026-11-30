"""Isolated Lux3D release experiment; no product changes or GPU claim."""
import argparse,hashlib,json,os,re,subprocess,tarfile,time,urllib.request
from pathlib import Path
BASE="https://huggingface.co"
RELEASE="https://github.com/FerrisMind/Lux3D/releases/download/b135/lux3d-b135-bin-ubuntu-x64-cpu.tar.gz"
SHA="473dfe80e3c17b3f168cc26666d41b4d0c09a16ee3aa9d9ab8e61422e434d65b"
MODELS={"triposr":("oxide-lab/TripoSR-GGUF","triposr-q8_0.gguf",600_000_000),"triposg":("oxide-lab/TripoSG-GGUF","triposg-q4_k.gguf",3_000_000_000)}
PIN="107cefdc244c39106fa830359024f6a2f1c78871"
def download(url,path,expected,size,limit):
    if not re.fullmatch(r"[a-f0-9]{64}",expected) or not 0<size<=limit:raise ValueError("invalid size or digest")
    if path.exists():
        with path.open("rb") as f:
            if path.stat().st_size==size and hashlib.file_digest(f,"sha256").hexdigest()==expected:return
        raise ValueError("corrupt cache")
    partial=path.with_suffix(path.suffix+".part");n=0;digest=hashlib.sha256()
    try:
        with urllib.request.urlopen(url,timeout=90) as r,partial.open("wb") as f:
            while True:
                chunk=r.read(1024*1024)
                if not chunk:break
                n+=len(chunk)
                if n>size:raise ValueError("oversized download")
                digest.update(chunk);f.write(chunk)
        if n!=size or digest.hexdigest()!=expected:raise ValueError("download integrity failure")
        partial.replace(path)
    finally:partial.unlink(missing_ok=True)
def main(family,out):
    import numpy as np,trimesh
    out.mkdir(parents=True,exist_ok=True)
    work=Path("/tmp/forge-lux3d");work.mkdir(exist_ok=True)
    report={"family":family,"runtime":"Lux3D b135","device":"cpu","physical_gpu":False,"quality_approved":False,"cases":[]}
    archive=work/"runtime.tar.gz"
    try:
        download(RELEASE,archive,SHA,17236003,20_000_000)
        with tarfile.open(archive) as tar:tar.extractall(work,filter="data")
        bins=[p for p in work.rglob("lux3d-cli") if p.is_file()]
        if len(bins)!=1:raise ValueError("unexpected binary layout")
        binary=bins[0];binary.chmod(0o755)
        repo,name,limit=MODELS[family]
        with urllib.request.urlopen(BASE+"/api/models/"+repo+"?blobs=true",timeout=45) as f:meta=json.load(f)
        rev=meta["sha"]
        if not re.fullmatch(r"[a-f0-9]{40}",rev):raise ValueError("invalid revision")
        siblings=meta["siblings"]
        report["published_files"]=[x["rfilename"] for x in siblings if isinstance(x.get("rfilename"),str)]
        exact=[x for x in siblings if x["rfilename"]==name]
        if not exact and family=="triposg":
            # Upstream documents TripoSG-1.5B-Q4_K naming, not an invented fixed filename.
            exact=[x for x in siblings if re.fullmatch(r"(?i)triposg(?:-1\.5b)?-q4_k\.gguf",x["rfilename"])]
        if len(exact)!=1:raise ValueError("published standalone quantized file missing or ambiguous")
        item=exact[0];name=item["rfilename"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.gguf",name):raise ValueError("unexpected model path")
        size=item["size"];digest=item["lfs"]["sha256"]
        model=work/name
        download(BASE+"/"+repo+"/resolve/"+rev+"/"+name,model,digest,size,limit)
        report["model"]={"repo":repo,"revision":rev,"name":name,"size":size,"sha256":digest}
        for obj in ("chair","flamingo"):
            src=out/(obj+".png")
            with urllib.request.urlopen("https://raw.githubusercontent.com/VAST-AI-Research/TripoSR/"+PIN+"/examples/"+obj+".png",timeout=45) as f:src.write_bytes(f.read(8_000_001))
            if src.stat().st_size>8_000_000:raise ValueError("fixture size")
            for rep in (1,2):
                folder=out/f"{obj}-r{rep}";folder.mkdir()
                target=folder/"model.glb"
                cmd=[str(binary),"run",family,"--device","cpu","--model-path",str(model),"--source",str(src.resolve()),"--output",str(target.resolve())]
                if family=="triposr":cmd+=["--mc-resolution","128","--mc-threshold","25"]
                else:cmd+=["--steps","2","--num-tokens","1024","--flash-decoder","false","--dense-octree-depth","5","--hierarchical-octree-depth","5"]
                t=time.monotonic()
                with (folder/"runtime.log").open("w") as log:
                    subprocess.run(["/usr/bin/time","-v",*cmd],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=420,env={**os.environ,"RAYON_NUM_THREADS":"2","OMP_NUM_THREADS":"2"})
                mesh=trimesh.load(target,force="mesh",process=False)
                if not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or np.ptp(mesh.vertices,axis=0).min()<=0:raise ValueError("invalid 3D")
                row={"object":obj,"repeat":rep,"seconds":time.monotonic()-t,"triangles":len(mesh.faces),"components":len(mesh.split(only_watertight=False)),"watertight":bool(mesh.is_watertight),"bytes":target.stat().st_size,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}
                report["cases"].append(row);print(row,flush=True)
                (out/"report.json").write_text(json.dumps(report,indent=2))
    except Exception as e:
        report["error_type"]=type(e).__name__
        report["error"]=str(e)[:300]
        raise
    finally:(out/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("family",choices=MODELS);p.add_argument("out",type=Path);a=p.parse_args();main(a.family,a.out)
