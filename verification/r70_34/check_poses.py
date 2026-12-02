"""Independent sampling of downloaded GLB animation tracks between keyframes."""
import json, os, pathlib, struct
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
ev=pathlib.Path(os.environ.get('FORGE_QA_OUTPUT','evidence34'))
report={}
for f in sorted(ev.glob('*.glb')):
 raw=f.read_bytes(); n=struct.unpack_from('<I',raw,12)[0];j=json.loads(raw[20:20+n]);binary=memoryview(raw)[28+n:]
 if not j.get('skins'):continue
 def arr(k):
  a=j['accessors'][k];v=j['bufferViews'][a['bufferView']]
  dt={5126:'<f4',5123:'<u2'}[a['componentType']]
  cols={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
  return np.frombuffer(binary,dtype=dt,count=a['count']*cols,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,cols)
 nodes=j['nodes'][:26]; parents={child:i for i,node in enumerate(nodes) for child in node.get('children',[])}
 local=np.array([node['translation'] for node in nodes]);rest=local.copy()
 for k in range(1,26):rest[k]+=rest[parents[k]]
 attrs=j['meshes'][0]['primitives'][0]['attributes']
 pos=arr(attrs['POSITION']);ids=arr(attrs['JOINTS_0']);weights=arr(attrs['WEIGHTS_0'])
 # Atlas seams duplicate positions and influences. They can be sampled once.
 primitive=j['meshes'][0]['primitives'][0]
 if 'indices' in primitive:
  a=j['accessors'][primitive['indices']];view=j['bufferViews'][a['bufferView']]
  dtype={5121:'u1',5123:'<u2',5125:'<u4'}[a['componentType']]
  indices=np.frombuffer(binary,dtype=dtype,count=a['count'],offset=view.get('byteOffset',0)+a.get('byteOffset',0))
 else:indices=np.arange(len(pos))
 _, idx, inverse=np.unique(pos,axis=0,return_index=True,return_inverse=True)
 faces=inverse[indices].reshape(-1,3)
 edges=np.unique(np.sort(np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]])),axis=1),axis=0)
 pos=pos[idx];ids=ids[idx];weights=weights[idx]
 lengths=np.linalg.norm(pos[edges[:,0]]-pos[edges[:,1]],axis=1)
 valid=lengths>1e-8;edges=edges[valid];lengths=lengths[valid]
 offset=pos[:,None,:]-rest[ids]; height=np.ptp(pos[:,1]); output={}
 for anim in j['animations']:
  first=anim['samplers'][0];kt=arr(first['input']).ravel(); t=np.linspace(kt[0],kt[-1],121)
  mat=np.broadcast_to(np.eye(3),(len(t),26,3,3)).copy()
  trans=np.broadcast_to(local,(len(t),26,3)).copy()
  for channel in anim['channels']:
   s=anim['samplers'][channel['sampler']];times=arr(s['input']).ravel();vals=arr(s['output']);k=channel['target']['node']
   if channel['target']['path']=='rotation':mat[:,k]=Slerp(times,Rotation.from_quat(vals))(t).as_matrix()
   else:
    for c in range(3):trans[:,k,c]=np.interp(t,times,vals[:,c])
  for k in range(1,26):
   parent=parents[k]
   trans[:,k]=np.einsum('fij,fj->fi',mat[:,parent],trans[:,k])+trans[:,parent];mat[:,k]=mat[:,parent]@mat[:,k]
  floor=[];motion=[];stretch=[]
  for r,tr in zip(mat,trans):
   pose=((np.einsum('nkij,nkj->nki',r[ids],offset)+tr[ids])*weights[:,:,None]).sum(1)
   stretch.append(float(np.quantile(np.linalg.norm(pose[edges[:,0]]-pose[edges[:,1]],axis=1)/lengths,.99)))
   floor.append(float(pose[:,1].min()/height))
   motion.append(float(np.linalg.norm(pose-pos,axis=1).max()/height))
  output[anim['name']]={'p99_edge_ratio_max':max(stretch),'min_floor_over_height':min(floor),'max_floor_over_height':max(floor),'max_motion_over_height':max(motion),'sampled_frames':len(t)}
 report[f.stem]=output
(ev/'interpolated_poses.json').write_text(json.dumps(report,indent=2))
if report:print(len(report),min(c['min_floor_over_height'] for r in report.values() for c in r.values()),max(c['max_floor_over_height'] for r in report.values() for c in r.values()))
