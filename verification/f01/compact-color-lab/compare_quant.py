from pathlib import Path
import sys,json
from PIL import Image,ImageDraw
import numpy as np,trimesh
from native_holdout import raster,get_spherical_cameras,enc,png
from compact import read

def run(d,prior):
    orig,rays=get_spherical_cameras(4,0.,1.9,40.,128,128)
    scores=[]
    w,h=209,209; sheet=Image.new("RGB",(w*5,3*h+42),"#212632")
    dr=ImageDraw.Draw(sheet)
    for j,label in enumerate(("Native","Existing GLB","Float reference","Compact 8-bit","Compact 16-bit")):
        dr.text((j*w+7,10),label,fill="#ffffff")
    for row,s in enumerate(("horse","bust","teapot")):
        src=(prior if s!="teapot" else d)/s
        mesh=trimesh.load(d/s/"generated.glb",force="scene",process=False).to_geometry()
        c=mesh.visual.vertex_colors[:,:3]/255.
        colors={}
        for bits in (8,16):
            j,data=read((d/s/f"compact-{bits}.glb").read_bytes())
            a=j["accessors"][j["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]]
            v=j["bufferViews"][a["bufferView"]]
            colors[bits]=np.frombuffer(data,dtype="u1" if bits==8 else "<u2",count=a["count"]*4,offset=v["byteOffset"]).reshape(-1,4)[:,:3].astype(float)/((1<<bits)-1)
        for i in (0,1,2):
            o,r=orig[i,0,0].numpy(),rays[i].numpy()
            v,mask=raster(mesh.vertices,mesh.faces,c,o,r)
            native=np.asarray(Image.open(src/f"{i}-native.png")).astype(float)/255
            inside=np.asarray(Image.open(src/f"{i}-mask.png"))>0
            assert np.logical_or(~inside,mask).all()
            signals=[native,enc(v[:,:,:3]),enc(v[:,:,3:])]
            for bits in (8,16):
                vq,_=raster(mesh.vertices,mesh.faces,colors[bits],o,r)
                signals.append(enc(vq[:,:,:3]))
            scores.append({"subject":s,"view":90*i,"tested_pixels":int(inside.sum()),
                 "mae_vs_native_255":{m:float(np.mean(np.abs((pic-native)[inside]))*255) for m,pic in zip(("stock","float","uint8","uint16"),signals[1:])},
                 "max_vs_float_255":{m:float(np.max(np.abs((pic-signals[2])[inside]))*255) for m,pic in zip(("uint8","uint16"),signals[3:])}})
            if i==0:
                for col,a in enumerate(signals):
                    im=Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8)).resize((194,171),Image.Resampling.NEAREST)
                    sheet.paste(im,(col*w+7,row*h+29))
                dr.text((8,row*h+203),s.upper()+" / 0 deg / common camera",fill="white")
    (d/"view-results.json").write_text(json.dumps(scores,indent=2)+"\n")
    sheet.save(d/"Forge_F01_Renk_Kucuk_Aday.jpg",quality=94)
if __name__=="__main__":run(*(Path(x) for x in sys.argv[1:]))
