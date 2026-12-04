"""Technical QA for actual GLB and FBX exported objects, using independent Blender imports."""
import argparse,json,sys
from pathlib import Path
import bpy

def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def import_one(path):
    scene()
    if path.suffix=='.glb':
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix=='.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif path.suffix=='.obj':
        bpy.ops.wm.obj_import(filepath=str(path))
    else:raise ValueError(path)
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    assert meshes, path
    verts, tris, degenerate=0,0,0
    for o in meshes:
        m=o.data
        m.calc_loop_triangles()
        verts+=len(m.vertices);tris+=len(m.loop_triangles)
        degenerate+=sum(p.area<1e-10 for p in m.loop_triangles)
    assert tris>100 and degenerate==0, (path,tris,degenerate)
    assert all(o.data.uv_layers for o in meshes)
    info={'triangles':tris,'vertices':verts,'degenerate_triangles':degenerate}
    if path.suffix=='.obj':
        return info
    rigs=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    assert len(rigs)==1,(path,rigs)
    rig=rigs[0];assert len(rig.data.bones)==26,(path,len(rig.data.bones))
    assert any(any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers) for o in meshes)
    ad=rig.animation_data
    candidate={**{a.name:a for a in bpy.data.actions}}
    for tr in ad.nla_tracks:
        for strip in tr.strips:candidate.setdefault(strip.name,strip.action)
        tr.mute=True
    for title in ('walk','attack','hurt','death'):
        matches=[(name,ac) for name,ac in candidate.items() if name==title or name.split('|')[-1]==title or name.split(' - ')[0]==title]
        assert matches,(path,title,list(candidate))
        ac=matches[0][1]
        ad.action=ac
        if hasattr(ac,'slots') and ac.slots:
            slot=ad.action_slot or ac.slots[0]
            ad.action_slot=slot
        start,end=ac.frame_range
        obs=[]
        for frame in (start,start+(end-start)*.25,(start+end)*.5,end-(end-start)*.25,end):
            bpy.context.scene.frame_set(int(round(frame)))
            obs.append([[round(value,5) for row in b.matrix for value in row] for b in rig.pose.bones])
        moving=sum(any(obs[i][j]!=obs[0][j] for i in range(1,len(obs))) for j in range(26))
        assert moving>=3,(path,title,moving,start,end)
        info[title]={'animated_bones_world':moving,'range_frames':[round(start,4),round(end,4)]}
    info['bones']=len(rig.data.bones)
    return info

p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
results={}
for folder in sorted(a.root.iterdir()):
    if not folder.is_dir():continue
    results[folder.name]={}
    for file in sorted(folder.iterdir()):
        if file.suffix in ('.glb','.fbx','.obj'):
            try: results[folder.name][file.suffix[1:]]=import_one(file.resolve())
            except Exception as ex:results[folder.name][file.suffix[1:]]={'error':repr(ex)}
assert results
a.report.write_text(json.dumps(results,indent=2)+'\n')
assert all(len(formats)==3 and all('error' not in v for v in formats.values()) for formats in results.values())
print('Pass:',len(results),'characters, 3 formats, 26 bones and four moving clips in GLB/FBX')
