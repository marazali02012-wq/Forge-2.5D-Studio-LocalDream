"""In-process balanced comparison of extraction on real encoded inputs."""
import argparse
import functools
import hashlib
import inspect
import json
import os
from pathlib import Path
import statistics
import time

import numpy as np
import torch
from cpu_probe import TSR, generate, load_model

HASHES = {
    "tsr/system.py":"a6046a0f172f73840dcb035d3df57f17bbd64acc39fa66510aa60fc674058671",
    "tsr/models/nerf_renderer.py":"17742b10438c65d6a55c7411342c80fdd2b17e4b4d9b11b74434c2f90142a32c"
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arrays(mesh):
    return [np.asarray(mesh.vertices),np.asarray(mesh.faces),np.asarray(mesh.visual.vertex_colors)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source","archer","teapot","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--no-copy",action="store_true")
    a=p.parse_args()
    for name,sha256 in HASHES.items():
        if a.no_copy and name=="tsr/models/nerf_renderer.py":
            sha256="f1a51e3bcafcaae070fb42c4535d6591f2a25a8493ba7ed244c98cbac95806e7"
        if sha(a.source/name)!=sha256:
            raise ValueError("Candidate source differs")
    if Path(inspect.getfile(TSR)).resolve().parent.parent != a.source.resolve():
        raise RuntimeError("Loaded the wrong TripoSR package")
    if os.environ.get("HF_HUB_OFFLINE")!="1":
        raise RuntimeError("Only run offline with pinned cached weights")
    a.out.mkdir()
    original=TSR.extract_mesh
    cached=[]
    @functools.wraps(original)
    def capture(self,codes,*args,**kwargs):
        mesh=original(self,codes,*args,**kwargs)
        cached.append((codes.detach().clone(),[x.copy() for x in arrays(mesh[0])]))
        return mesh
    TSR.extract_mesh=capture
    try:
        os.environ["FORGE_EXPERIMENT_DENSITY_ONLY"]="0"
        for label,q in (("archer",a.archer),("teapot",a.teapot)):
            generate(a.out/(label+"-prime"),q,128,False)
    finally:
        TSR.extract_mesh=original
    assert len(cached)==2
    model=load_model(os.environ["FORGE_MODEL_PATH"])
    cases={}
    for (label,order),(scene,expected) in zip((("archer","0110"),("teapot","1001")),cached,strict=True):
        cases[label]=[]
        for active in order:
            os.environ["FORGE_EXPERIMENT_DENSITY_ONLY"]=active
            with torch.inference_mode():
                t=time.perf_counter()
                current=model.extract_mesh(scene,True,resolution=128)[0]
                elapsed=time.perf_counter()-t
            matches=[np.array_equal(x,y) for x,y in zip(arrays(current),expected,strict=True)]
            if not all(matches):
                raise RuntimeError(f"{label} changes positions, topology or vertex colors")
            cases[label].append({"enabled":active=="1","seconds":elapsed, "exact":matches})
    aggregate={}
    for label,vals in cases.items():
        off=statistics.median(v["seconds"] for v in vals if not v["enabled"])
        on=statistics.median(v["seconds"] for v in vals if v["enabled"])
        aggregate[label]={"off_s":off,"on_s":on,"percent_reduction":(1-on/off)*100}
    (a.out/"paired.json").write_text(json.dumps({"orders":cases,"summary":aggregate},indent=2)+"\n")


if __name__=="__main__":
    main()
