"""Create a hash-guarded lab API copy and test true HTTP colors off vs on."""
from pathlib import Path
from argparse import ArgumentParser
from PIL import Image,ImageOps
import json,os,shutil
from http_ab import PINNED_IMPORTS,api_server,request_model,sha
from lab_gate import eligible

IMPORT=b"from inference_worker import InferenceWorker\n"
ANCHOR=b'                data=source.read_bytes()\n'
PATCH=b'''                if eligible(os.getenv("FORGE_LAB_STATIC_LINEAR16",""),self.server.server_address[0],self.path,resolution) and fits_editor(data):
                    data=maybe_linear(data,fits_editor)
'''
def prepare(src,d):
    d.mkdir()
    for name,digest in PINNED_IMPORTS.items():
        x=(src/name).read_bytes()
        if sha(x)!=digest:raise ValueError("Unpinned worker source")
        (d/name).write_bytes(x)
    for name in ("lab_gate.py","compact.py","float_reference.py"):
        shutil.copyfile(Path(__file__).with_name(name),d/name)
    p=d/"private_api.py"; raw=p.read_bytes()
    if raw.count(IMPORT)!=1 or raw.count(ANCHOR)!=1:raise ValueError("Ambiguous insertion")
    new=raw.replace(IMPORT,IMPORT+b"from lab_gate import eligible,maybe_linear\n").replace(ANCHOR,ANCHOR+PATCH)
    if new.replace(b"from lab_gate import eligible,maybe_linear\n",b"").replace(PATCH,b"")!=raw:
        raise ValueError("Candidate is not exactly reversible")
    p.write_bytes(new)
    return p

def main(home,d,reference):
    if os.getenv("HF_HUB_OFFLINE")!="1":raise ValueError("Use pinned offline model")
    src=home/"rig/studio/cloud-ai"
    api=prepare(src,d/"worker-copy")
    for name in ("horse","bust"):
        with Image.open(d/(name+"-input.jpg")) as f:
            i=ImageOps.exif_transpose(f).convert("RGB");i.thumbnail((768,768));i.save(d/(name+".png"))
    os.environ["FORGE_CPU_THREADS"]="4"
    rows=[]
    for mode in ("off","on"):
        if mode=="off":os.environ.pop("FORGE_LAB_STATIC_LINEAR16",None)
        else:os.environ["FORGE_LAB_STATIC_LINEAR16"]="1"
        p=d/mode;p.mkdir()
        with api_server(api,p/"scratch",p/"server.log") as server:
            for name in ("horse","bust","teapot"):
                visitor=p/(name+".glb")
                r=request_model(server,d/(name+".png"),False,visitor)
                expected=reference/name/("generated.glb" if mode=="off" else "compact-16.glb")
                assert sha(visitor.read_bytes())==sha(expected.read_bytes()),(name,mode)
                r.update(mode=mode,subject=name,exact_file_match=True)
                print(json.dumps(r),flush=True);rows.append(r)
    (d/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

if __name__=="__main__":
    p=ArgumentParser()
    for k in ("home","dest","reference"):p.add_argument(k,type=Path)
    a=p.parse_args();main(*(x.resolve() for x in (a.home,a.dest,a.reference)))
