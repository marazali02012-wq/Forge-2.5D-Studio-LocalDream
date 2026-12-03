"""Use the verified local Forge photo projection, with strict vertex visibility."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
import forge_color as F,forge_orient as O
from optics import get_spherical_cameras,raster,enc,png

FIX={"warrior":"d815e721967ea3d6163823e518bfc9edb03d3ba7ae33fbf1e3c1c760cc1b5550",
"mercury":"0bf3f7c269b05a0b5d6ef6ca9be6ca9bb62491c7bccccee826fefc6f297df011"}

def checksum(b):return hashlib.sha256(b).hexdigest()
def shade(v,pitch):
    a=np.radians(pitch);c,s=np.cos(a),np.sin(a)
    return np.stack((v[:,0],v[:,1]*c-v[:,2]*s,v[:,1]*s+v[:,2]*c),axis=1)
def xy(v,mask,p):
    return F._mapping(shade(v,p)[:,:2],mask)
def mask_for(points,faces,mask):
    h,w=mask.shape
    canvas=Image.new("1",(w,h))
    dr=ImageDraw.Draw(canvas)
    for f in faces:dr.polygon([tuple(a) for a in points[f]],fill=1)
    return np.asarray(canvas,bool)
def depth_buffer(p,z,f,t):
    h,w=t.shape;dep=np.full((h,w),-np.inf)
    for ids in f:
        a=p[ids];u,v=a[1:]-a[0];q=u[0]*v[1]-u[1]*v[0]
        if abs(q)<1e-9:continue
        x0,y0=np.maximum(np.ceil(a.min(0)).astype(int),0)
        x1,y1=np.minimum(np.floor(a.max(0)).astype(int),[w-1,h-1])
        if x1<x0 or y1<y0:continue
        X,Y=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1))
        R,S=X-a[0,0],Y-a[0,1]
        b=(R*v[1]-S*v[0])/q; c=(u[0]*S-u[1]*R)/q
        g=(b>=0)&(c>=0)&(b+c<=1)
        zz=z[ids[0]]+b*(z[ids[1]]-z[ids[0]])+c*(z[ids[2]]-z[ids[0]])
        y,x=Y[g],X[g];dep[y,x]=np.maximum(dep[y,x],zz[g])
    return dep

def recolor(data,linear):
    src,bin=O._split(data)
    new=json.loads(json.dumps(src));O._primitive(new)["attributes"].pop("COLOR_0")
    dst=F.add_vertex_colors(O._pack(new,bin),linear)
    nh,nb=O._split(dst)
    assert bytes(nb[:len(bin)])==bytes(bin)
    for k in ('POSITION','NORMAL'):
        np.testing.assert_array_equal(O.read_attribute(dst,k),O.read_attribute(data,k))
    np.testing.assert_array_equal(O.read_indices(dst),O.read_indices(data))
    vals=F.read_vertex_colors(dst)
    np.testing.assert_allclose(vals,linear,atol=.50001/65535,rtol=0)
    return dst

def run(d):
    rows={}
    ro,rd=get_spherical_cameras(8,5.,1.9,40.,224,224)
    cams=[(0,"photo-side"),(1,"oblique"),(2,"left"),(4,"rear"),(6,"right")]
    for n,dig in FIX.items():
        src=(d/"inputs"/(n+".glb")).read_bytes();assert checksum(src)==dig
        p=d/n;p.mkdir()
        xyz=O.read_attribute(src,"POSITION");normal=O.read_attribute(src,"NORMAL")
        faces=O.read_indices(src)
        original=F.read_vertex_colors(src)
        prior=F.srgb_to_linear(original)
        bv,bn=F.raw_to_editor(xyz),F.raw_to_editor(normal)
        im=Image.open(d/"inputs"/(n+"-rgba.png")).convert("RGBA")
        rgba=np.asarray(im);mask=rgba[:,:,3]>127;hh,ww=mask.shape
        # Select from five pre-specified camera pitches using only alpha overlap.
        fits=[]
        for pt in (-12,-6,0,6,12):
            sil=mask_for(xy(bv,mask,pt),faces,mask)
            score=float(np.count_nonzero(mask&sil)/np.count_nonzero(mask|sil))
            fits.append((score,pt))
        fit,pt=max(fits,key=lambda t:(t[0],-abs(t[1])))
        if fit<.80:
            rows[n]={"status":"rejected by silhouette anchor prior to coloring","fit":fit,"pitches":fits};continue
        pixel=xy(bv,mask,pt);posed=shade(bv,pt);nor=shade(bn,pt)
        dep=depth_buffer(pixel,posed[:,2],faces,mask)
        ix=np.clip(np.around(pixel[:,0]).astype(int),0,ww-1)
        iy=np.clip(np.around(pixel[:,1]).astype(int),0,hh-1)
        depth=dep[iy,ix];tol=.008*np.linalg.norm(np.ptp(bv,axis=0))
        fitsmask=F.inside_mask(pixel,mask,margin=.012)
        use=fitsmask & (nor[:,2]>.18) & np.isfinite(depth) & (np.abs(posed[:,2]-depth)<tol)
        rgb=(rgba[iy,ix,:3]/255.).astype(float)
        dist=distance_transform_edt(mask)[iy,ix]
        # Smooth color boundary, no geometry adaptation; a rear vertex with
        # negative normal or hidden depth cannot pick a photo color.
        weights=np.clip((nor[:,2]-.18)/.45,0,1)*np.clip(dist/8,0,1)*use
        blend=prior+weights[:,None]*(F.srgb_to_linear(rgb)-prior)
        assert np.array_equal(blend[~use],prior[~use]) and not np.any(use&(nor[:,2]<=0))
        base=recolor(src,prior);cand=recolor(src,blend)
        (p/"base.glb").write_bytes(base);(p/"project.glb").write_bytes(cand)
        assert np.array_equal(F.read_vertex_colors(base)[~use],F.read_vertex_colors(cand)[~use])
        regions={}
        for ci,k in cams:
            origin,ray=ro[ci,0,0].numpy(),rd[ci].numpy()
            A,m=raster(xyz,faces,prior,origin,ray);B,mm=raster(xyz,faces,blend,origin,ray)
            assert np.array_equal(m,mm)
            ac,bc=enc(A[:,:,:3]),enc(B[:,:,:3])
            png(p/f"{k}-base.png",ac);png(p/f"{k}-project.png",bc)
            regions[k]={"masked_mean_rgb_change_255":float(np.abs((ac-bc)[m]).mean()*255),"silhouette_exact":True}
        maskoverlay=rgba[:,:,:3].copy()
        maskoverlay[iy[use],ix[use],:]=[0,210,130]
        Image.fromarray(maskoverlay).save(p/"eligible-vertices.png")
        rows[n]={"status":"rendered","alignment_iou":float(fit),"chosen_pitch":pt,"pitches":fits,
                 "vertices":len(xyz),"eligible_vertices":int(use.sum()),"back_or_hidden_unchanged":int((~use).sum()),
                 "triangles":len(faces),"glb_bytes":len(cand),"source_sha":dig,"base_sha":checksum(base),"candidate_sha":checksum(cand),
                 "views":regions,"vertex_geometry_exact":True}
    (d/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":run(Path(sys.argv[1]))
