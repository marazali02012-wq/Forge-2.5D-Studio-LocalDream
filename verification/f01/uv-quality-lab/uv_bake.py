"""CPU-only true TripoSR surface color from dense UV samples, not new geometry."""
from pathlib import Path
import hashlib,json,os,sys,time
from PIL import Image,ImageOps
import numpy as np
import torch,trimesh,xatlas
from scipy.ndimage import distance_transform_edt,map_coordinates
import cpu_probe as c
from optics import get_spherical_cameras,raster,enc,png

FIX={
 "warrior":("e0732c301ea8eec9d4b059920532d45ea592524638acd12f3e0e3bc5ec04242b","d815e721967ea3d6163823e518bfc9edb03d3ba7ae33fbf1e3c1c760cc1b5550"),
 "mercury":("7c31f932437b0b66ba0779ca129b649f73c10b92e4c0f9647c91fcd74dc1ed9b","0bf3f7c269b05a0b5d6ef6ca9be6ca9bb62491c7bccccee826fefc6f297df011")
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def atlas(mesh,size):
    a=xatlas.Atlas();a.add_mesh(mesh.vertices,mesh.faces)
    options=xatlas.PackOptions();options.resolution=size;options.padding=4;options.bilinear=True
    a.generate(pack_options=options)
    vm,faces,uv=a[0]
    assert (vm[faces]==mesh.faces).all() and a.atlas_count==1
    uv=np.asarray(uv,dtype=np.float64)
    assert np.isfinite(uv).all() and uv.min()>=0 and uv.max()<=1
    return vm,faces,uv,int(a.get_mesh_chart_count(0))

def surface_samples(vertices,faces,uv,size):
    # xatlas UV has lower-left origin. Work in top-left PNG pixels and let
    # Trimesh convert UVs when it writes glTF TEXCOORD_0.
    xy=np.stack((uv[:,0]*size-.5,(1.-uv[:,1])*size-.5),axis=1)
    canvas=np.zeros((size,size,3),np.float32)
    occupied=np.zeros((size,size),bool)
    for tri in faces:
        p=xy[tri];a,b=p[1:]-p[0];det=a[0]*b[1]-a[1]*b[0]
        if abs(det)<1e-8:continue
        x0,y0=np.maximum(np.ceil(p.min(0)).astype(int),0)
        x1,y1=np.minimum(np.floor(p.max(0)).astype(int),size-1)
        if x1<x0 or y1<y0:continue
        x,y=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1))
        u=((x-p[0,0])*b[1]-(y-p[0,1])*b[0])/det
        v=(a[0]*(y-p[0,1])-a[1]*(x-p[0,0]))/det
        w=np.stack([1-u-v,u,v],-1);hit=w.min(-1)>=-1e-7
        if hit.any():
            canvas[y[hit],x[hit]]=w[hit]@vertices[tri]
            occupied[y[hit],x[hit]]=True
    assert occupied.sum()>5000
    return canvas,occupied

def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("Pinned offline model")
    torch.set_num_threads(4)
    model=c.load_model(os.environ["FORGE_MODEL_PATH"]);extract=model.extract_mesh
    cams=[(0,"photo-side"),(1,"oblique"),(2,"left"),(4,"rear"),(6,"right")]
    o,r=get_spherical_cameras(8,5.,1.9,40.,224,224)
    rows={}
    for n,(pinhash,pinnedbase) in FIX.items():
        p=d/n;p.mkdir();photo=d/"source"/(n+".jpg");assert sha(photo)==pinhash
        with Image.open(photo) as im:
            im=ImageOps.exif_transpose(im).convert("RGBA");im.thumbnail((768,768));im.save(p/"request.png")
        scene=[]
        def cap(z,*a,**kw):
            scene.append(z.detach()[0]);return extract(z,*a,**kw)
        model.extract_mesh=cap
        c.generate(p,p/"request.png",128,False)
        model.extract_mesh=extract
        source=p/"generated.glb";actual=sha(source)
        if actual!=pinnedbase:raise ValueError(("stock SHA mismatch",n,actual))
        stock=trimesh.load(source,force="scene",process=False).to_geometry()
        size=768
        t=time.monotonic();vm,faces,uv,charts=atlas(stock,size)
        vertices=stock.vertices[vm]
        surface,support=surface_samples(vertices,faces,uv,size)
        code=scene.pop()
        with torch.inference_mode():
            rgba=model.renderer.query_triplane(model.decoder,torch.from_numpy(surface[support]),code)["color"].numpy()
        tex=np.zeros((size,size,3),dtype=np.uint8);tex[support]=np.rint(np.clip(rgba,0,1)*255).astype(np.uint8)
        dist,idx=distance_transform_edt(~support,return_indices=True);gutter=(dist>0)&(dist<=4)
        tex[gutter]=tex[idx[0][gutter],idx[1][gutter]]
        image=Image.fromarray(tex,"RGB");image.save(p/"texture.png",optimize=True)
        mat=trimesh.visual.material.PBRMaterial(baseColorTexture=image,roughnessFactor=1.0,metallicFactor=0.0)
        new=trimesh.Trimesh(vertices=vertices,faces=faces,vertex_normals=stock.vertex_normals[vm],process=False,
                            visual=trimesh.visual.TextureVisuals(uv=uv,material=mat))
        np.testing.assert_array_equal(new.vertices[new.faces],stock.vertices[stock.faces])
        u=p/"uv.glb";new.export(u,include_normals=True)
        exact=trimesh.load(u,force="scene",process=False).to_geometry()
        np.testing.assert_allclose(exact.vertices[exact.faces],stock.vertices[stock.faces],atol=0,rtol=0)
        assert exact.visual.kind=="texture" and exact.visual.material.baseColorTexture is not None
        row={"stock_sha":actual,"uv_sha":sha(u),"vertices_before":len(stock.vertices),"vertices_after_chart_seams":len(new.vertices),
            "triangles":len(stock.faces),"stock_bytes":source.stat().st_size,"uv_bytes":u.stat().st_size,"texture_size":size,
            "supported_texels":int(support.sum()),"chart_count":charts,"gutter_texels":int(gutter.sum()),
            "local_bake_seconds":time.monotonic()-t,"compared":{}}
        for i,k in cams:
            o0,ray=o[i,0,0].numpy(),r[i].numpy()
            with torch.inference_mode():native=model.renderer(model.decoder,code,o[i],r[i]).numpy()
            V,mask=raster(stock.vertices,stock.faces,stock.visual.vertex_colors[:,:3]/255.,o0,ray)
            acc,uvmask=raster(vertices,faces,np.column_stack((uv,np.zeros(len(uv)))),o0,ray)
            assert np.array_equal(uvmask,mask)
            uvimg=np.ones_like(native); coords=np.vstack(((1.-acc[:,:,1][mask])*size-.5,acc[:,:,0][mask]*size-.5))
            for j in range(3):uvimg[:,:,j][mask]=map_coordinates(tex[:,:,j].astype(float)/255,coords,order=1,mode="nearest")
            prior=enc(V[:,:,3:])
            for m,v in [("native",native),("vertex",prior),("uv",uvimg)]:png(p/f"{k}-{m}.png",v)
            region=mask & (native.min(2)<.90)
            err=lambda s:round(float(np.abs(s[region]-native[region]).mean()*255),3)
            row["compared"][k]={"vertices_vs_native_mae":err(prior),"uv_vs_native_mae":err(uvimg),"pixels":int(region.sum())}
        rows[n]=row
        (d/"progress.json").write_text(json.dumps(rows,indent=2)+"\n")
    (d/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":run(Path(sys.argv[1]))
