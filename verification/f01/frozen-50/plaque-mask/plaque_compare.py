import hashlib,json
from pathlib import Path
from PIL import Image,ImageChops
import numpy as np,trimesh
source=Image.open('hayvan-10-191986.jpg').convert('RGB')
guided=Image.open('hayvan-10-191986-plate-a.png')
assert ImageChops.difference(source,guided.convert('RGB')).getbbox() is None
out={'source_rgb_same':True,'input_alpha_bbox':list(guided.getchannel('A').getbbox()),'input_alpha_share':round(np.mean(np.array(guided.getchannel('A'))==255),5)}
for k,n in [('stock','hayvan-10-191986'),('manual','hayvan-10-191986-plate')]:
 p=Path(n+'.glb');m=trimesh.load(p,force='mesh')
 report=json.loads(Path(n+'-raw/report.json').read_text())
 ex=sorted(m.extents)
 out[k]={'prepared_foreground_bbox':report['foreground_bbox'],'prepared_foreground_size':report['foreground_size'],'triangle_count':len(m.faces),'components':report['components'],'watertight':report['watertight'],'small_to_large_aabb':round(float(ex[0]/ex[-1]),5),'medium_to_large_aabb':round(float(ex[1]/ex[-1]),5),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'seconds':report['seconds']}
Path('plaque-comparison.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
