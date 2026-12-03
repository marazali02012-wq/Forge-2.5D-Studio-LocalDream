"""Measure downloaded files, and keep any rejected character separate from animated output."""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import numpy as np
from PIL import Image, ImageDraw
import trimesh
from hard10_cpu_qa import render

OUT = Path(os.environ.get("FORGE_QA_OUTPUT", "evidence34"))
INPUTS = Path(os.environ.get("FORGE_QA_IMAGES", "cases"))
REQUIRED = {"walk", "attack", "hurt", "death"}


def measure(path):
    data = path.read_bytes()
    assert struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data))
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    binary = data[28+size:]
    mesh = trimesh.load(path, force="mesh", process=False)
    mesh.merge_vertices(merge_tex=True, merge_norm=True)
    primitive = doc["meshes"][0]["primitives"][0]
    attr = primitive["attributes"]
    clips = [animation["name"] for animation in doc.get("animations", [])]
    joints = [len(s["joints"]) for s in doc.get("skins", [])]
    texture = None
    uv_count = 0
    if "TEXCOORD_0" in attr:
        uv_count = doc["accessors"][attr["TEXCOORD_0"]]["count"]
        material = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]
        tex = doc["textures"][material["baseColorTexture"]["index"]]
        view = doc["bufferViews"][doc["images"][tex["source"]]["bufferView"]]
        offset = view.get("byteOffset", 0)
        with Image.open(io.BytesIO(binary[offset:offset+view["byteLength"]])) as image:
            image.load()
            texture = list(image.size)
    return {"triangles": len(mesh.faces), "unique_vertices": len(mesh.vertices), "extents": mesh.extents.tolist(),
            "volume": float(mesh.volume), "closed": bool(mesh.is_watertight),
            "consistent_winding": bool(mesh.is_winding_consistent), "components": len(mesh.split(only_watertight=False)),
            "degenerate_triangles": int(np.count_nonzero(mesh.area_faces <= 1e-12)),
            "joints": joints, "clips": clips, "uv_vertices": uv_count, "exported_vertices": doc["accessors"][attr["POSITION"]]["count"], "embedded_texture": texture,
            "animated_contract": joints == [26] and REQUIRED <= set(clips) and
                {"JOINTS_0", "WEIGHTS_0", "TEXCOORD_0"} <= set(attr) and bool(texture),
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def static_diagnostic(src, target):
    request = Request(os.environ["FORGE_QA_API"] + "/v1/generate", data=src.read_bytes(),
                      headers={"Authorization": "Bearer " + os.environ["FORGE_API_TOKEN"], "Content-Type": "image/png"})
    start = time.monotonic()
    try:
        with urlopen(request, timeout=330) as response:
            data = response.read(8000001)
            assert response.headers.get_content_type() == "model/gltf-binary" and len(data) <= 8000000
        target.write_bytes(data)
        render(trimesh.load(target, force="mesh", process=False), src, target.with_suffix(".jpg"))
        return dict(measure(target), seconds=round(time.monotonic()-start, 3))
    except HTTPError as error:
        return {"status": error.code, "seconds": round(time.monotonic()-start, 3)}


def contact_sheet(name):
    labels = [("source", INPUTS / (name + ".png"))]
    labels += [(label, OUT / f"{name}_{key}.jpg") for label,key in
               [("front","0"),("right","90"),("back","180"),("left","270"),("top","top"),("diagonal","45"),("walk","clip_walk"),
                ("attack","clip_attack"),("hurt","clip_hurt"),("death","clip_death")]]
    canvas = Image.new("RGB", (870, 720), "#29313c")
    pen = ImageDraw.Draw(canvas)
    for i,(label,path) in enumerate(labels):
        if not path.exists():
            continue
        x = i % 3 * 290
        y = i // 3 * 180
        with Image.open(path).convert("RGBA") as image:
            image.thumbnail((288,155))
            canvas.paste(image, (x+(290-image.width)//2,y+(155-image.height)//2), image)
        pen.text((x+7,y+157), label, fill="white")
    canvas.save(OUT / (name+"-sheet.jpg"), quality=87)


if __name__ == "__main__":
    rows=json.loads((OUT/"e2e.json").read_text())
    for name,row in rows.items():
        model=OUT/(name+".glb")
        if model.exists():
            row["downloaded_model"]=measure(model)
            contact_sheet(name)
        elif row.get("status")==422:
            dest=OUT/"static-only"
            dest.mkdir(exist_ok=True)
            row["static_diagnostic"]=static_diagnostic(INPUTS/(name+".png"), dest/(name+".glb"))
        print(name, json.dumps(row), flush=True)
        (OUT/"measurements.json").write_text(json.dumps(rows, indent=2))
    for row in rows.values():
        if "downloaded_model" in row:
            model=row["downloaded_model"]
            assert model["animated_contract"] and model["closed"] and model["consistent_winding"] and model["volume"] > 0
            assert model["exported_vertices"]<=30_000 and model["triangles"]<=60_000 and model["bytes"]<=8_000_000
            assert model["sha256"] == row["glb_sha256"]
