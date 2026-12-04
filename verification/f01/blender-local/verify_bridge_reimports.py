"""Technical QA for actual GLB and FBX exported objects, using independent Blender imports."""
import argparse,json,sys
from pathlib import Path
import bpy

def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def import_one(path,titles):
    scene()
    if path.suffix=='.glb':
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix=='.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif path.suffix=='.obj':
        bpy.ops.wm.obj_import(filepath=str(path))
    else:raise ValueError(path)
    shapes={b.custom_shape for a in bpy.context.scene.objects if a.type=='ARMATURE' for b in a.pose.bones if b.custom_shape}
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH' and o not in shapes]
    assert meshes, path
    verts, tris, degenerate=0,0,0
    for o in meshes:
        m=o.data
        m.calc_loop_triangles()
        verts+=len(m.vertices);tris+=len(m.loop_triangles)
        degenerate+=sum(p.area<=1e-14 for p in m.loop_triangles)
    assert tris>100, (path,tris,degenerate)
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
    for title in titles:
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

a,rig,obj,root,out=map(Path,sys.argv[sys.argv.index('--')+1:])
clips=('walk','attack','hurt','death')
d={'fresh_triposr_glb':import_one(a,clips),'fresh_triposr_fbx':import_one(rig,clips),'fresh_triposr_obj':import_one(obj,clips),
   'fbx_transferred_glb':import_one(root,('fbx-01-attack','fbx-02-death','fbx-03-hurt','fbx-04-walk'))}
out.write_text(json.dumps(d,indent=2)+'\n')
print('Export replay: fresh TripoSR GLB/FBX/OBJ and imported FBX motion GLB passed')
