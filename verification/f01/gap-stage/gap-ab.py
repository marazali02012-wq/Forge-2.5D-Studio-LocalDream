"""Frozen F01 comparison: same masked RGB and network latent, only mesh extraction density changes."""
import hashlib,json,math,os,sys,time,zipfile
from pathlib import Path
import torch, numpy as np
from PIL import Image,ImageOps
from io import BytesIO
from cpu_probe_profiled import load_model,mask_session
from tsr.utils import remove_background
root,z=Path(sys.argv[1]),sys.argv[2]; rowlist=json.loads((root/"stock/inputs.json").read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
torch.set_num_threads(4)
with zipfile.ZipFile(z) as f:
 manifest=f.read("F01_COHORT_50.json");assert sha(manifest)=="fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5"
 for row in rowlist:
  case=row["case"]; raw=f.read("frozen_photos/"+row["photo"]); assert sha(raw)==row["sha256"]
  (root/f"{case}-source.jpg").write_bytes(raw)
  with Image.open(BytesIO(raw)) as im: im=ImageOps.exif_transpose(im).convert("RGBA")
  im.thumbnail((768,768)); alpha=remove_background(im,mask_session())
  bb=alpha.getchannel("A").point(lambda a:255 if a>=8 else 0).getbbox()
  cut=alpha.crop(bb); size=math.ceil(max(cut.size)/.85); padded=Image.new("RGBA",(size,size))
  padded.alpha_composite(cut,((size-cut.width)//2,(size-cut.height)//2)); padded.save(root/f"{case}-rgba.png")
  a=padded.getchannel("A"); a.save(root/f"{case}-alpha.png")
  bg=Image.new("RGBA",padded.size,(128,128,128,255)); bg.alpha_composite(padded); rgb=bg.convert("RGB")
  rgb.save(root/f"{case}-inference.png")
  model=load_model(os.environ["FORGE_MODEL_PATH"]); t=time.monotonic()
  with torch.inference_mode():
   latent=model([rgb],device="cpu"); assert torch.isfinite(latent).all()
   out={"case":case,"source_SHA256":sha(raw),"input_rgb_SHA256":sha(rgb.tobytes()),"alpha_size":[size,size],"forward_seconds":time.monotonic()-t,"samples":[]}
   for res in [128,192]:
    t=time.monotonic(); m=model.extract_mesh(latent,True,resolution=res)[0]
    if m.is_watertight and m.volume<0: m.invert()
    path=root/f"{case}-{res}.glb";m.export(path,include_normals=True)
    out["samples"].append({"res":res,"seconds":time.monotonic()-t,"vertices":len(m.vertices),"triangles":len(m.faces),"components":int(m.body_count),"watertight":bool(m.is_watertight),"bytes":path.stat().st_size,"SHA256":sha(path.read_bytes()),"exact_previous_stocks":path.read_bytes()==(root/f"stock/{case}.glb").read_bytes()})
  (root/f"{case}-ab.json").write_text(json.dumps(out,indent=2)+"\n")
  print(case,out["samples"],flush=True)
