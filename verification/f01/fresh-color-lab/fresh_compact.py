"""Isolated staging of two locally generated, native-render-verified fixtures."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
import compact as c
from fresh_native import get_spherical_cameras, raster, enc, png
from PIL import Image,ImageDraw
import trimesh

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def evidence(d):
    rows=json.loads((d/"results.json").read_text())
    if {r["subject"] for r in rows}!={"flamingo","iso_house"} or len(rows)!=6:
        raise ValueError("Incomplete native evidence")
    origin,rays=get_spherical_cameras(4,0.,1.9,40.,128,128)
    registry={}
    scores=[]
    sheet=Image.new("RGB",(4*235,6*236+40),"#202536")
    dr=ImageDraw.Draw(sheet)
    for i,text in enumerate(("Native TripoSR","Stock GLB","16-bit candidate","Shared measurement mask")):
        dr.text((i*235+10,9),text,fill="white")
    row_num=0
    for subject in ("iso_house","flamingo"):
        case=d/subject;p=case/"generated.glb";raw=p.read_bytes();digest=sha(p)
        group=[r for r in rows if r["subject"]==subject]
        actual=json.loads((case/"report.json").read_text())
        if not actual["real_generation"] or actual["resolution"]!=128 or not all(r["glb_sha256"]==digest for r in group):
            raise ValueError("Only evidence-bound 128 production")
        if not all(r["screen_mae_decode_before_export"]<r["screen_mae_stock"] for r in group):
            raise ValueError("No consistent native gain")
        old=c.KNOWN_STATIC
        try:
            c.KNOWN_STATIC=old|{digest}
            out,stats=c.make(raw,16)
            a,bin0,idx,ci,lo,hi=c.layout(raw); b,bin1=c.read(out)
        finally:
            c.KNOWN_STATIC=old
        assert a["meshes"]==b["meshes"] and a["scenes"]==b["scenes"]
        for k,(left,right) in enumerate(zip(a["bufferViews"],b["bufferViews"])):
            if k==ci:continue
            x,y=left.get("byteOffset",0),right.get("byteOffset",0)
            assert bin0[x:x+left["byteLength"]]==bin1[y:y+right["byteLength"]]
        view=b["bufferViews"][ci]; offset=view["byteOffset"]; end=offset+view["byteLength"]
        q=np.frombuffer(bin1[offset:end],dtype="<u2").reshape(-1,4)
        assert np.all(q[:,3]==65535)
        colors=q[:,:3]/65535.
        model=trimesh.load(p,force="scene",process=False).to_geometry()
        registry[subject]={"source_input_sha256":group[0]["photo_sha256"],"raw_sha256":digest,"candidate_sha256":stats["sha256"],
                           "stock_bytes":len(raw),"candidate_bytes":len(out),"triangles":actual["faces"],"vertices":actual["vertices"],
                           "closed":actual["watertight"],"color_quantization_max_255":stats["max_srgb_255_quantization"]}
        (case/"candidate.glb").write_bytes(out)
        for i in (0,1,2):
            C,hit=raster(model.vertices,model.faces,colors,origin[i,0,0].numpy(),rays[i].numpy())
            candidate=enc(C[:,:,:3]);png(case/f"{i}-compact16.png",candidate)
            mask=np.asarray(Image.open(case/f"{i}-mask.png"))>0
            assert mask.sum()>100 and np.all(hit[mask])
            image=lambda key:np.asarray(Image.open(case/f"{i}-{key}.png").convert("RGB"),dtype=float)/255
            native=image("native");stock=image("stock")
            err=lambda x:round(float(np.mean(np.abs((x-native)[mask]))*255),3)
            scores.append({"subject":subject,"azimuth":i*90,"pixels":int(mask.sum()),"mae_stock":err(stock),"mae_16":err(candidate)})
            assert err(candidate)<err(stock)
            for col,key in enumerate(("native","stock","compact16","mask")):
                im=Image.open(case/f"{i}-{key}.png").convert("RGB").resize((210,205),Image.Resampling.NEAREST)
                sheet.paste(im,(col*235+10,row_num*236+30))
                dr.text((col*235+11,row_num*236+236),f"{subject} / {i*90} deg",fill="white")
            row_num+=1
    (d/"temporary-fixture-registry.json").write_text(json.dumps(registry,indent=2)+"\n")
    (d/"compact-results.json").write_text(json.dumps(scores,indent=2)+"\n")
    sheet.save(d/"Forge_F01_Yeni_Renk_Girdileri.jpg",quality=94)

if __name__=="__main__":evidence(Path(sys.argv[1]))
