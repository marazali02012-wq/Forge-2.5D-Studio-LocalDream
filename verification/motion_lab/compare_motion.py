"""Parallel motion experiment on previous real TripoSR outputs."""
import os,pathlib,subprocess,sys,json,hashlib
import numpy as np
from PIL import Image,ImageDraw
OUT=pathlib.Path('motion-lab-qa')
OUT.mkdir(exist_ok=True)
CLIPS=('idle','walk','attack','hurt','death')
summary={}
for name in ('robot','knight'):
    src=pathlib.Path('inputs')/name/'r70-29-qa/real-generated-raw.glb'
    assert src.is_file(),src
    summary[name]={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest()}
    for mode in ('baseline','candidate'):
        dest=OUT/name/mode
        env=dict(os.environ,FORGE_MOTION_LAB='1' if mode=='candidate' else '0',FORGE_MOTION_LAB_QA='1',FORGE_CONTACT_QA='1')
        subprocess.run([sys.executable,'studio/cloud-ai/rig_adaptive.py',str(src),str(dest),'--texture'],env=env,check=True)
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
                sheet=Image.new('RGB',(110*len(frames),344),(31,38,49))
                for i,a in enumerate(frames):
                    for j,axis in enumerate((0,2)):
                        scale=100/h
                        p=np.stack([a[:,axis]*scale+55,158-a[:,1]*scale],axis=1)
                        depth=a[:,2 if axis==0 else 0]
                        tile=Image.new('RGB',(110,172),(31,38,49));td=ImageDraw.Draw(tile)
                        for fi in np.argsort(depth[faces].mean(1)):
                            td.polygon([tuple(v) for v in p[faces[fi]]],fill=tuple(rgb[fi]))
                        td.line((2,158,108,158),fill=(150,150,150))
                        td.text((4,2),f'{i*10}% '+('front' if j==0 else 'side'),fill='white')
                        sheet.paste(tile,(i*110,j*172))
                sheet.save(dest/f'{clip}_cycle.jpg',quality=85)
            summary[name][mode]=stats
        (dest/'poses.npz').unlink()
    for clip in CLIPS:
        a=summary[name]['baseline'][clip];b=summary[name]['candidate'][clip]
        assert b['max_motion']>=.70*a['max_motion'],(name,clip,'reduced motion')
    for clip in ('idle','walk'):
        for key in ('max_motion','p99_edge_ratio_max'):
            assert abs(summary[name]['baseline'][clip][key]-summary[name]['candidate'][clip][key])<1e-6,(name,clip,key)
(OUT/'comparison.json').write_text(json.dumps(summary,indent=2))
print('MOTION_LAB_NUMERIC_PASS: two real meshes, five clips, baseline and candidate; visual acceptance pending')
