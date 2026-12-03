"""Compare 78%, stock 85%, and 90% object fill at the same 128 resolution."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys
from PIL import Image, ImageOps
from http_ab import api_server, request_model, PINNED_IMPORTS

def patch_probe(raw, fraction):
    anchor = b"canvas=max(size,int(np_ceil(size/0.85)))"
    if fraction not in (78, 85, 90) or raw.count(anchor) != 1:
        raise ValueError("Unexpected ratio or pinned source anchor")
    return raw.replace(anchor, anchor.replace(b"0.85",f"0.{fraction}".encode()))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main(home, dest):
    src = home / "rig/studio/cloud-ai"
    for name, expected in PINNED_IMPORTS.items():
        if sha(src/name) != expected:
            raise ValueError(f"Unpinned source {name}")
    if os.environ.get("HF_HUB_OFFLINE") != "1":
        raise ValueError("Offline weights required")
    os.environ.update(FORGE_CPU_THREADS="4", FORGE_CPU_PERSIST="0")
    golden = {}
    for label, digest in {
        "bust":"5f008775e037176b3f25ccbae185949320d0d1e0bae47465cc43cf28d303e1b5",
        "horse":"fbe600139a792bfb93f20bcc85f815654dd4bdb046abc5482eb8ce1857902370",
    }.items():
        photo = dest/"reference"/"source"/(label+"-input.jpg")
        if sha(photo) != digest:
            raise ValueError(f"Unpinned image {label}")
        with Image.open(photo) as origin:
            im = ImageOps.exif_transpose(origin).convert("RGB")
            im.thumbnail((768,768))
            im.save(dest/(label+".png"))
        golden[label] = sha(dest/"reference"/"baseline"/(label+".glb"))
    rows = []
    for ratio in (85, 78, 90):
        out = dest/str(ratio)
        out.mkdir()
        app = out/"api"
        app.mkdir()
        for name in PINNED_IMPORTS:
            shutil.copyfile(src/name, app/name)
        probe = app/"cpu_probe.py"
        probe.write_bytes(patch_probe(probe.read_bytes(),ratio))
        with api_server(app/"private_api.py",out/"scratch",out/"server.log") as server:
            for label in ("bust", "horse"):
                path = out/(label+".glb")
                row = request_model(server,dest/(label+".png"),False,path)
                row.update(label=label, nominal_fill_percent=ratio, resolution=128,
                           stock_archive_exact=sha(path)==golden[label])
                if ratio==85 and not row["stock_archive_exact"]:
                    raise ValueError("Stock GLB does not match archived output")
                rows.append(row)
                print(json.dumps(row),flush=True)
    (dest/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
