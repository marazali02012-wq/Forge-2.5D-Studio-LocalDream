from pathlib import Path
import numpy as np,trimesh
from PIL import Image
import sys,json,struct
p=Path(sys.argv[1]);rows={}
for n in ("warrior","mercury"):
    s=p/n
    a,b=[trimesh.load(s/x,force="scene",process=False).to_geometry() for x in ("generated.glb","uv.glb")]
    np.testing.assert_array_equal(a.vertices[a.faces], b.vertices[b.faces])
    np.testing.assert_array_equal(np.asarray(b.visual.material.baseColorTexture),np.asarray(Image.open(s/"texture.png")))
    r=(s/"uv.glb").read_bytes();size=struct.unpack_from("<I",r,12)[0];doc=json.loads(r[20:20+size])
    uv=doc["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_0"]
    assert doc["accessors"][uv]["count"]==len(b.vertices)
    rows[n]={"triangles_xyz_exact":True,"embedded_pixels_exact":True,"triangles":len(a.faces),
             "texture_format":doc["images"][0]["mimeType"],"uv_accessor_count":doc["accessors"][uv]["count"]}
(p/"integrity.json").write_text(json.dumps(rows,indent=2)+"\n")
