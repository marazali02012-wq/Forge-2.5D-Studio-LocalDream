import math,json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
from rembg import new_session, remove
from forge_texture import texture_model
from forge_orient import read_attribute,read_indices
stock,out=map(Path,sys.argv[1:]); session=new_session("u2netp")
def ordered_corners(data):
 v=read_attribute(data,'POSITION')[read_indices(data).reshape(-1,3)]
 i=np.lexsort((v[:,:,2],v[:,:,1],v[:,:,0]),axis=1)
 return np.take_along_axis(v,i[:,:,None],axis=1)
for r in json.loads((stock/"inputs.json").read_text()):
 k=r["case"]
 with Image.open(stock/"pool"/r["photo"]) as im:
  im=ImageOps.exif_transpose(im).convert("RGBA")
 im.thumbnail((768,768))
 fg=remove(im,session=session)
 fg=fg.crop(fg.getchannel("A").point(lambda a:255 if a>=8 else 0).getbbox())
 sz=math.ceil(max(fg.size)/.85)
 rgba=Image.new("RGBA",(sz,sz));rgba.alpha_composite(fg,((sz-fg.width)//2,(sz-fg.height)//2))
 gray=Image.new('RGBA',rgba.size,(128,128,128,255));gray.alpha_composite(rgba)
 orig=Image.open(stock/k/'input.png').convert("RGB")
 assert np.array_equal(np.asarray(orig),np.asarray(gray.convert("RGB"))), "preprocessed RGB must match stock"
 data=(stock/f'{k}.glb').read_bytes()
 glb,tex,stats=texture_model(data,rgba,size=1024,max_vertices=30000)
 assert np.array_equal(ordered_corners(data),ordered_corners(glb)), "geometry corner order drift"
 stats.update(stock_preprocessing_pixel_exact=True,positions_per_face_corner_set_exact=True)
 (out/f'{k}-uv.glb').write_bytes(glb); tex.save(out/f'{k}-atlas.jpg',quality=88)
 (out/f'{k}-uv.json').write_text(json.dumps(stats,indent=2)+"\n")
 print(k,stats,flush=True)
