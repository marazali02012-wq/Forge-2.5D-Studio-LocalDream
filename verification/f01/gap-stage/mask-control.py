"""Hand-marked local diagnostic only: four visible basket gaps, no automatic geometry cuts."""
from pathlib import Path
from PIL import Image,ImageDraw
import hashlib,json,sys,os
import torch,numpy as np
from cpu_probe_profiled import load_model
w=Path(sys.argv[1]); sha=lambda b:hashlib.sha256(b).hexdigest()
p=Image.open(w/"object-28-rgba.png").convert("RGBA"); sz=p.width
a=p.getchannel("A"); d=a.copy(); paint=ImageDraw.Draw(d)
# Points on the first, clearly visible row of openings at a 400 px square.
marks=[(143,140,5,7),(177,128,5,7),(212,139,5,6),(251,128,5,6)]
for x,y,rx,ry in marks:
 paint.ellipse(tuple(round(v*sz/400) for v in (x-rx,y-ry,x+rx,y+ry)),fill=0)
old,new=np.asarray(a),np.asarray(d)
changed=np.count_nonzero(old!=new);assert changed>0 and changed/(sz*sz)<.02
p.putalpha(d); bg=Image.new("RGBA",p.size,(128,128,128,255));bg.alpha_composite(p);RGB=bg.convert("RGB")
RGB.save(w/"basket-gap-control-input.png");d.save(w/"basket-gap-control-alpha.png")
torch.set_num_threads(4);m=load_model(os.environ["FORGE_MODEL_PATH"])
with torch.inference_mode():
 z=m([RGB],device="cpu");assert torch.isfinite(z).all();g=m.extract_mesh(z,True,resolution=128)[0]
if g.is_watertight and g.volume<0:g.invert()
glb=w/"basket-gap-control.glb";g.export(glb,include_normals=True)
out={"manual":True,"marks_on_400_square":marks,"opacity_at_marks_before":[int(old[round(y*sz/400),round(x*sz/400)]) for x,y,_,_ in marks],"opacity_at_marks_after":[int(new[round(y*sz/400),round(x*sz/400)]) for x,y,_,_ in marks],"changed_mask_pixels":int(changed),"fraction":changed/(sz*sz),"same_resolution":128,"glb_SHA256":sha(glb.read_bytes()),"triangles":len(g.faces)}
(w/"basket-gap-control.json").write_text(json.dumps(out,indent=2)+"\n")
print(out)
