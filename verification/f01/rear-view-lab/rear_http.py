"""Generate from three independent licensed photos; the old result is only loaded."""
import argparse
import json
import os
from pathlib import Path
from PIL import Image, ImageOps
from http_ab import api_server, request_model, sha, PINNED_IMPORTS

PHOTOS=[("near_front","bust-DP242105.jpg"),("side","bust-DT5748.jpg"),("rear_control","bust-DP242106.jpg")]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("api","sources","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    if os.getenv("HF_HUB_OFFLINE")!="1":raise RuntimeError("Use exact, offline weights")
    api=a.api.resolve()
    for name,digest in PINNED_IMPORTS.items():
        if sha((api.parent/name).read_bytes())!=digest:
            raise ValueError("Pinned CPU API mismatch")
    d=json.loads((a.sources/"manifest.json").read_text())
    manifest=next(x for x in d if x["object_id"]==207699 and x["public_domain"])
    index={x["file"]:x for x in manifest["photos"]}
    if sha((a.sources/"bust.glb").read_bytes())!="83d67e61b7e8efff385326ecac403c0c8d44ac02745c66a18eb15e1edce65d2c":
        raise ValueError("Old asset bytes do not match")
    if any(index[f]["model_input"] or sha((a.sources/f).read_bytes())!=index[f]["sha256"] for _,f in PHOTOS):
        raise ValueError("Wrong input or the old input photo")
    a.out.mkdir()
    os.environ["FORGE_CPU_THREADS"]="4"
    out=[]
    with api_server(api,a.out/"scratch",a.out/"server.log") as server:
        for label,f in PHOTOS:
            img=a.out/(label+".png")
            with Image.open(a.sources/f) as original:
                im=ImageOps.exif_transpose(original).convert("RGB"); im.thumbnail((768,768)); im.save(img)
            row=request_model(server,img,False,a.out/(label+".glb"))
            row.update(label=label,source=index[f],input_pixels=list(im.size),forced_rig=False,resolution=128)
            out.append(row)
    (a.out/"results.json").write_text(json.dumps(out,indent=2)+"\n")

if __name__=="__main__":main()
