"""Approximate unobstructed ray fraction in manually fixed cage compartments.
Orthographic mesh silhouettes, not pixel transparency or texture-derived gaps.
The metric is descriptive and does not constitute the user-facing quality gate.
"""
import io,json,math
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image,ImageDraw
import trimesh
d=Path(__file__).resolve().parent
with ZipFile(d/'stock-final.zip') as z:
    stock=z.read('bilesik_ve_ince-10-W60171166.glb')
meshes={'stock':trimesh.load(io.BytesIO(stock),file_type='glb',force='mesh',process=True), 'candidate':trimesh.load(d/'run'/'50-triposg-bf16.glb',force='mesh',process=True)}
cut=d/'run'/'50-triposg-bf16-plate-cut-editor.glb'
if cut.exists():meshes['plate_cut_editor']=trimesh.load(cut,force='mesh',process=True)
out={}
for label,m in meshes.items():
    # Axis verified against each raw engine's glTF coordinates—not the artifact-inflated longest axis.
    up=2 if label=='stock' else 1;others=[i for i in range(3) if i!=up];v=np.array(m.vertices)
    vals=[]
    for angle in (0,45,90,135):
        th=math.radians(angle)
        xy=np.column_stack((v[:,others[0]]*math.cos(th)+v[:,others[1]]*math.sin(th),v[:,up]))
        norm=(xy-xy.min(axis=0))/(np.ptp(xy,axis=0))
        norm[:,1]=1-norm[:,1]
        pix=np.round(norm*383).astype(int)
        im=Image.new('1',(384,384));draw=ImageDraw.Draw(im)
        for tri in m.faces:draw.polygon([tuple(pix[i]) for i in tri],fill=1)
        a=np.array(im,dtype=bool)
        def miss(x0,x1,y0,y1):
            return round(float(1-a[int(y0*384):int(y1*384),int(x0*384):int(x1*384)].mean()),4)
        # Antecedently fixed bands from source reference: upper and lower
        # window levels, excluding the base, floor braces and peripheral silhouette.
        vals.append({'degrees':angle,'upper_clear':miss(.23,.77,.39,.48),'lower_clear':miss(.23,.77,.54,.62)})
    out[label]={'triangles':len(m.faces),'vertices':len(m.vertices),'extents':list(map(float,m.extents)),
                'vertical_axis':up,'projection':vals,'largest_components':sorted((len(c.faces) for c in m.split(only_watertight=False)),reverse=True)[:8]}
(d/'run'/'cavity-measure.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out))
