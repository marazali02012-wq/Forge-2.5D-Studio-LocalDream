"""Single-photo causal test: manually remove only the museum pins (not hooves)."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from PIL import Image
import numpy as np
from http_ab import api_server, request_model, PINNED_IMPORTS

PHOTO="fbe600139a792bfb93f20bcc85f815654dd4bdb046abc5482eb8ce1857902370"
GOLDEN="bc9a824fd802608dda6c7906097aa9d18d4d39941a6eb4fb35b8156491d3172b"
REGIONS=((72,464,88,507),(274,487,296,507)) # half-open, photo coordinates
ANCHOR=b'            fg=raw.crop(bounds)\n'

def hashfile(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def bbox(alpha):
    return Image.fromarray(alpha).point(lambda a:255 if a>=8 else 0).getbbox()

def erase_only_pins(src, regions):
    if src.shape!=(624,468,4):
        raise ValueError("Unexpected photo shape")
    dest=src.copy()
    counts=[]
    for x0,y0,x1,y1 in regions:
        a=dest[y0:y1,x0:x1,3]
        counts.append(int(np.count_nonzero(a)))
        a[:]=0
    return dest,counts

def fix_bbox(raw, box):
    if raw.count(ANCHOR)!=1 or len(box)!=4:
        raise ValueError("Single verified crop anchor required")
    return raw.replace(ANCHOR,f"            bounds={tuple(box)!r}\n".encode()+ANCHOR)

def main(home,d):
    if os.environ.get("HF_HUB_OFFLINE")!="1" or hashfile(d/"horse-input.jpg")!=PHOTO or hashfile(d/"archive-horse.glb")!=GOLDEN:
        raise ValueError("Offline pinned files required")
    src=home/"rig/studio/cloud-ai"
    if not all(hashfile(src/n)==h for n,h in PINNED_IMPORTS.items()):
        raise ValueError("Unpinned runtime")
    os.environ["FORGE_CPU_THREADS"]="4"
    orig=np.array(Image.open(d/"stock.png").convert("RGBA"))
    edited,counts=erase_only_pins(orig,REGIONS)
    b0,b1=bbox(orig[:,:,3]),bbox(edited[:,:,3])
    if min(counts)<=0 or not b0 or not b1 or not np.array_equal(orig[:,:,:3],edited[:,:,:3]):
        raise ValueError("No single-alpha treatment")
    Image.fromarray(edited).save(d/"pins-removed.png")
    report={"regions_xyxy_exclusive":REGIONS,"alpha_nonzero_changed_by_region":counts,
            "alpha_ge8_before":int((orig[:,:,3]>=8).sum()),"alpha_ge8_after":int((edited[:,:,3]>=8).sum()),
            "original_bbox":b0,"edited_bbox":b1,"runs":[]}
    for label,png,force in [("stock","stock.png",False),("clean-natural","pins-removed.png",False)]+(
        [("clean-fixed","pins-removed.png",True)] if b0!=b1 else []):
        case=d/label;case.mkdir()
        engine=case/"api";engine.mkdir()
        for n in PINNED_IMPORTS:
            shutil.copyfile(src/n,engine/n)
        if force:
            probe=engine/"cpu_probe.py";probe.write_bytes(fix_bbox(probe.read_bytes(),b0))
        key=case/"horse.glb"
        with api_server(engine/"private_api.py",case/"scratch",case/"server.log") as service:
            row=request_model(service,d/png,False,key)
        row.update(label=label,pinned_crop=force,sha_matches_archive=hashfile(key)==GOLDEN)
        if label=="stock" and not row["sha_matches_archive"]:
            raise ValueError("Stock-path GLB must match archive exactly")
        report["runs"].append(row)
        (d/"progress.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(row),flush=True)
    (d/"results.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__": main(*(Path(s).resolve() for s in sys.argv[1:]))
