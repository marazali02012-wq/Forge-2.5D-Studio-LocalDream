"""Reconstruct two licensed museum photograph inputs with the pinned Forge CPU API."""
from argparse import ArgumentParser
from pathlib import Path
import json
import os
import time
from PIL import Image, ImageOps
from http_ab import api_server, request_model, sha, PINNED_IMPORTS

def main():
    p=ArgumentParser(description=__doc__)
    for name in ("api","bust","horse","out"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    if os.getenv("HF_HUB_OFFLINE")!="1":
        raise ValueError("Use pinned weights in offline mode")
    api=a.api.resolve()
    for name,digest in PINNED_IMPORTS.items():
        if sha((api.parent/name).read_bytes())!=digest:
            raise ValueError("Unexpected pinned source")
    a.out.mkdir()
    os.environ["FORGE_CPU_THREADS"]="4"
    rows=[]
    with api_server(api,a.out/"scratch",a.out/"server.log") as server:
        for label,source in [("bust",a.bust),("horse",a.horse)]:
            with Image.open(source) as original:
                im=ImageOps.exif_transpose(original).convert("RGB")
                im.thumbnail((768,768))
                png=a.out/(label+".png")
                im.save(png)
            result=request_model(server,png,False,a.out/(label+".glb"))
            result.update(source_sha256=sha(source.read_bytes()),input_pixels=list(im.size),
                          label=label, resolution=128, forced_rig=False)
            rows.append(result)
    (a.out/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

if __name__=="__main__": main()
