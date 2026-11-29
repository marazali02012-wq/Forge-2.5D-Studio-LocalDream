"""Parallel motion experiment on previous real TripoSR outputs."""
import os,pathlib,subprocess,sys,json,hashlib,struct
from scipy.spatial.transform import Rotation
import numpy as np
from PIL import Image,ImageDraw
OUT=pathlib.Path('motion-lab-qa')
OUT.mkdir(exist_ok=True)
CLIPS=('idle','walk','attack','hurt','death')
summary={}
# Audit the exported GLB's actual right-hand position relative to its shoulder;
# whole-body displacement can pass even if the arm does not deliver a strike.
def wrist_audit(path):
    raw=path.read_bytes();n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);binary=raw[28+n:]
    nodes=g['nodes'][:26];parents={c:i for i,node in enumerate(nodes) for c in node.get('children',[])}
    assert nodes[11]['name']=='upperarm.R' and nodes[13]['name']=='hand.R'
    def array(k):
        a=g['accessors'][k];v=g['bufferViews'][a['bufferView']];cols={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        return np.frombuffer(binary,dtype='<f4',count=a['count']*cols,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],cols)
    a=next(a for a in g['animations'] if a['name']=='attack');count=len(array(a['samplers'][0]['input']))
    R=np.broadcast_to(np.eye(3),(count,26,3,3)).copy();T=np.broadcast_to(np.array([n['translation'] for n in nodes]),(count,26,3)).copy()
    for c in a['channels']:
        sam=a['samplers'][c['sampler']];v=array(sam['output']);k=c['target']['node']
        if c['target']['path']=='rotation':R[:,k]=Rotation.from_quat(v).as_matrix()
        else:T[:,k]=v
    for k in range(1,26):
        p=parents[k];T[:,k]=np.einsum('fij,fj->fi',R[:,p],T[:,k])+T[:,p];R[:,k]=R[:,p]@R[:,k]
    rel=T[:,13]-T[:,11];d=rel-rel[0];length=np.linalg.norm(T[0,12]-T[0,11])+np.linalg.norm(T[0,13]-T[0,12]);assert length>0
    return {'forward_reach_over_arm_length':float(d[:,2].max()/length),'windup_over_arm_length':float(-d[:,2].min()/length),'return_error':float(np.linalg.norm(d[-1])/length),'peak_frame':int(np.argmax(d[:,2]))}
VIEWS=[('front',0.),('attack-side',-np.pi/2),('three-quarter',-np.pi/4)]
def projected(a,angle):
    return np.stack([a[:,0]*np.cos(angle)-a[:,2]*np.sin(angle),a[:,1],a[:,0]*np.sin(angle)+a[:,2]*np.cos(angle)],axis=1)
for name in ('robot','knight'):
    src=pathlib.Path('inputs')/name/'r70-29-qa/real-generated-raw.glb'
    assert src.is_file(),src
    summary[name]={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest()}
    for mode in ('baseline','candidate'):
        dest=OUT/name/mode
        env=dict(os.environ,FORGE_MOTION_LAB='1' if mode=='candidate' else '0',FORGE_MOTION_LAB_QA='1',FORGE_CONTACT_QA='1')
        subprocess.run([sys.executable,'studio/cloud-ai/rig_adaptive.py',str(src),str(dest),'--texture'],env=env,check=True)
    # Shared frame bounds from both modes; no per-pose camera or cropping.
    bounds={}
    for clip in CLIPS:
        all_frames=[]
        for mode in ('baseline','candidate'):
            with np.load(OUT/name/mode/'poses.npz') as poses:
                all_frames.extend(poses[f'{clip}_cycle_{i:02d}'] for i in range(0,31,3))
        views=[projected(a,angle) for a in all_frames for _,angle in VIEWS]
        lo=np.min([a.min(axis=0) for a in views],axis=0);hi=np.max([a.max(axis=0) for a in views],axis=0)
        bounds[clip]=(lo,hi)
    for mode in ('baseline','candidate'):
        dest=OUT/name/mode
        report=json.loads((dest/'report.json').read_text())
        assert report['joints']==26 and set(report['clips'])==set(CLIPS)
        with np.load(dest/'poses.npz') as poses:
            vertices=poses['vertices'];faces=poses['faces'];colors=poses['colors'][:,:3];h=float(np.ptp(vertices[:,1]))
            assert h>0
            rgb=np.rint(colors[faces].mean(axis=1)).astype(int)
            stats={}
            for clip in CLIPS:
                keys=[f'{clip}_cycle_{i:02d}' for i in range(0,31,3)]
                frames=[poses[k] for k in keys]
                assert all(np.isfinite(a).all() and a.shape==vertices.shape for a in frames)
                end_delta=float(np.linalg.norm(frames[-1]-frames[0],axis=1).max()/h)
                stats[clip]={'end_delta_over_height':end_delta,'sampled_visual_frames':len(frames),**report['clips'][clip]}
                assert report['clips'][clip]['accepted'],(name,mode,clip)
                if clip!='death':assert end_delta<1e-4,(name,mode,clip,end_delta)
                else:assert end_delta>.1,(name,mode,clip,end_delta)
                lo,hi=bounds[clip];w,height=160,180
                scale=min((w-20)/max(hi[0]-lo[0],hi[2]-lo[2],1e-6),(height-36)/max(hi[1],h,1e-6))
                sheet=Image.new('RGB',(w*len(frames),len(VIEWS)*height),(31,38,49))
                for i,a in enumerate(frames):
                    for j,(view,angle) in enumerate(VIEWS):
                        v=projected(a,angle);center=(lo[0]+hi[0])/2
                        p=np.stack([(v[:,0]-center)*scale+w/2,height-12-v[:,1]*scale],axis=1)
                        assert p[:,0].min()>=2 and p[:,0].max()<=w-2 and p[:,1].min()>=18 and p[:,1].max()<=height-2,(name,mode,clip,i,view,'cropped')
                        depth=v[:,2]
                        tile=Image.new('RGB',(w,height),(31,38,49));td=ImageDraw.Draw(tile)
                        for fi in np.argsort(depth[faces].mean(1)):
                            td.polygon([tuple(v) for v in p[faces[fi]]],fill=tuple(rgb[fi]))
                        td.line((2,height-12,w-2,height-12),fill=(150,150,150))
                        td.text((4,2),f'{i*10}% '+view,fill='white')
                        sheet.paste(tile,(i*w,j*height))
                sheet.save(dest/f'{clip}_cycle.jpg',quality=85)
            stats['attack']['wrist_audit']=wrist_audit(dest/'robot_rig_candidate.glb')
            summary[name][mode]=stats
        (dest/'poses.npz').unlink()
    for clip in CLIPS:
        a=summary[name]['baseline'][clip];b=summary[name]['candidate'][clip]
        assert b['max_motion']>=.70*a['max_motion'],(name,clip,'reduced motion')
    # The more expressive strike must not merely change timing: increase actual displacement.
    a=summary[name]['baseline']['attack'];b=summary[name]['candidate']['attack']
    assert b['max_motion']>=1.10*a['max_motion'],(name,'attack needs visible increase',a['max_motion'],b['max_motion'])
    selected=b['strike_selection'];assert selected['passed'] and selected['selected']['gain']>=.70
    assert selected['selected']['strain']<1.48
    print('STRIKE_SELECTION',name,json.dumps(selected))
    wa=a['wrist_audit'];wb=b['wrist_audit']
    print('WRIST_AUDIT',name,json.dumps({'baseline':wa,'candidate':wb}))
    assert wb['forward_reach_over_arm_length']>=1.10*wa['forward_reach_over_arm_length'],(name,'right wrist forward reach',wa,wb)
    assert wb['windup_over_arm_length']>.025 and wb['return_error']<1e-5,(name,'windup/return',wb)
    for clip in ('idle','walk'):
        for key in ('max_motion','p99_edge_ratio_max'):
            assert abs(summary[name]['baseline'][clip][key]-summary[name]['candidate'][clip][key])<1e-6,(name,clip,key)
(OUT/'comparison.json').write_text(json.dumps(summary,indent=2))
print('MOTION_LAB_NUMERIC_PASS: two real meshes, five clips, baseline and candidate; visual acceptance pending')
