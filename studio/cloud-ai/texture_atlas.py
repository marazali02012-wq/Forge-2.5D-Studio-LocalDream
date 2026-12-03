"""Bake a linear vertex-color surface to a non-overlapping padded UV atlas."""
from io import BytesIO
import math
import numpy as np
from PIL import Image

def bake_faces(faces, linear_rgb):
    # Four interior texels plus border. Each triangle interpolates the source
    # corner colors. Duplicating seam vertices keeps joints and normals exact.
    pitch = 8
    columns = math.ceil(math.sqrt(len(faces)))
    rows = math.ceil(len(faces) / columns)
    width, height = pitch * columns, pitch * rows
    tile_x = np.arange(len(faces)) % columns * pitch
    tile_y = np.arange(len(faces)) // columns * pitch
    uv = np.empty((len(faces), 3, 2), dtype='<f4')
    for j, (x,y) in enumerate(((1,1),(5,1),(1,5))):
        uv[:,j,0] = (tile_x+x+.5)/width
        uv[:,j,1] = (tile_y+y+.5)/height
    colors = linear_rgb[faces]
    pixels = np.zeros((height,width,3),dtype=np.uint8)
    for y in range(pitch):
        for x in range(pitch):
            u,v = np.clip([(x-1)/4,(y-1)/4],0,1)
            if u+v>1: u,v = u/(u+v),v/(u+v)
            linear = colors[:,0]*(1-u-v)+colors[:,1]*u+colors[:,2]*v
            srgb = np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)
            pixels[tile_y+y,tile_x+x] = np.rint(np.clip(srgb,0,1)*255)
    stream = BytesIO()
    Image.fromarray(pixels).save(stream,format='PNG')
    return uv.reshape(-1,2),stream.getvalue()


def bake_mobile(vertices, faces, linear_rgb, size=1024):
    """Bake the reconstructed colours on shared xatlas charts, keeping topology and skin indices."""
    import xatlas
    from scipy.ndimage import distance_transform_edt

    atlas = xatlas.Atlas()
    atlas.add_mesh(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32))
    pack = xatlas.PackOptions()
    pack.resolution = size
    pack.padding = 3
    atlas.generate(pack_options=pack)
    original, indices, uv = atlas[0]
    if len(original) > 30_000 or len(indices) > 60_000 or atlas.atlas_count != 1:
        raise ValueError("UV atlas exceeds the mobile mesh budget")
    mapped = original[indices].astype(np.int64)
    # A chart may rotate the corner order but may not reverse a face.
    if not np.all(np.any(np.stack([np.all(mapped == np.roll(faces, i, axis=1),axis=1) for i in range(3)]),axis=0)):
        raise ValueError("Atlas changed the surface or its winding")
    if not np.isfinite(uv).all() or np.any((uv < 0) | (uv > 1)):
        raise ValueError("Invalid UV coordinates")
    pixels = np.zeros((size, size, 3),np.uint8)
    filled = np.zeros((size, size),bool)
    # glTF uses top-left UV coordinates. Use the same coordinates for baking and export.
    for tri, colours in zip(uv[indices] * size, linear_rgb[mapped]):
        lo = np.maximum(0,np.floor(tri.min(0)).astype(int))
        hi = np.minimum(size-1,np.floor(tri.max(0)).astype(int))
        x, y = np.meshgrid(np.arange(lo[0],hi[0]+1)+.5, np.arange(lo[1],hi[1]+1)+.5)
        a, b, c = tri
        bx, by = b-a
        cx, cy = c-a
        det = bx*cy-by*cx
        if abs(det) < 1e-12:
            continue
        u = ((x-a[0])*cy-(y-a[1])*cx)/det
        v = (bx*(y-a[1])-by*(x-a[0]))/det
        keep = (u>=0) & (v>=0) & (u+v<=1)
        yy, xx = np.nonzero(keep)
        if len(xx):
            rgb = np.clip(colours[0]+u[keep,None]*(colours[1]-colours[0])+v[keep,None]*(colours[2]-colours[0]),0,1)
            srgb = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
            pixels[lo[1]+yy,lo[0]+xx] = np.rint(srgb*255).astype(np.uint8)
            filled[lo[1]+yy,lo[0]+xx] = True
    if not filled.any():
        raise ValueError("Empty atlas")
    nearest = distance_transform_edt(~filled,return_distances=False,return_indices=True)
    stream = BytesIO()
    Image.fromarray(pixels[nearest[0],nearest[1]]).save(stream,format="PNG")
    return original, indices, uv.astype("<f4"), stream.getvalue()
