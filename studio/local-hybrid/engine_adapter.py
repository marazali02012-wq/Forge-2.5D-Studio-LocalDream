"""Optional local Hunyuan3D-2 shape adapter. No external inference or model downloads."""
import json,os,sys
from pathlib import Path
SUBFOLDER="hunyuan3d-dit-v2-0"

def asset_paths(root):
 root=Path(root).resolve();files=[root/SUBFOLDER/f for f in ("config.yaml","model.fp16.safetensors")]
 for f in files:
  if not f.is_file() or not f.stat().st_size:raise FileNotFoundError(f"Required local asset: {f.name}")
 return files

def validate_mesh(mesh):
 if len(mesh.vertices)<100 or len(mesh.faces)<100:raise ValueError("Adapter did not produce a nontrivial mesh")
 import numpy as np
 if not np.isfinite(np.asarray(mesh.vertices)).all():raise ValueError("Non-finite mesh positions")

def execute(device,root,source,out):
 sys.path.insert(0,str(Path(__file__).resolve().parent))
 from network_guard import no_inet
 no_inet()
 os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
 asset_paths(root)
 if not device.startswith("cuda:"):raise ValueError("Hunyuan shape needs local CUDA")
 import torch
 if not torch.version.cuda or not torch.cuda.is_available():raise ValueError("CUDA unavailable in the engine runtime")
 from PIL import Image,ImageOps
 Image.MAX_IMAGE_PIXELS=20000000
 with Image.open(source) as src:
  if src.format not in ("PNG","WEBP") or src.width*src.height>20000000:raise ValueError("Use a transparent PNG or WebP up to 20 MP")
  img=ImageOps.exif_transpose(src).convert("RGBA")
 alpha=img.getchannel("A").getextrema()
 if alpha[0]==255 or alpha[1]==0:raise ValueError("Hunyuan experimental adapter requires pre-cut RGBA")
 img.thumbnail((768,768))
 from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
 import struct
 pipeline=Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(str(root.resolve()),subfolder=SUBFOLDER,variant="fp16",use_safetensors=True,device=device)
 mesh=pipeline(image=img,num_inference_steps=30,octree_resolution=256,generator=torch.Generator(device=device).manual_seed(12345),output_type="trimesh")[0]
 validate_mesh(mesh)
 glb=mesh.export(file_type="glb");assert 28<=len(glb)<=8*1024*1024 and struct.unpack_from("<4sII",glb)==(b"glTF",2,len(glb))
 (out/"generated.glb").write_bytes(glb)
 (out/"report.json").write_text(json.dumps({"device":device,"real_generation":True,"engine":"hunyuan3d-2-shape","vertices":len(mesh.vertices),"faces":len(mesh.faces),"texture":False,"network_guard":"Linux seccomp self-check passed"},indent=2)+"\n")

if __name__=="__main__":
 device,assets,source,out=sys.argv[1:]
 execute(device,Path(assets),Path(source),Path(out))
