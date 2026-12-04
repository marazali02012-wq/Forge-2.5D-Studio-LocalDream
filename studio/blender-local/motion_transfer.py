"""Transfer FBX clips only between compatible 26-joint rest skeletons."""
import math,re
import bpy
from mathutils import Matrix

def attach_motion(fbx, target):
    scene=bpy.context.scene
    target_rest={b.name:target.matrix_world @ b.matrix_local for b in target.data.bones}
    if len(target_rest)!=26:raise ValueError("FBX motion transfer requires one 26-joint target")
    old_objs=set(bpy.data.objects);old_actions=set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(fbx),use_anim=True,use_image_search=False)
    imported=set(bpy.data.objects)-old_objs
    arms=[x for x in imported if x.type=='ARMATURE']
    if len(arms)!=1:raise ValueError("FBX must contain one armature")
    donor=arms[0]
    da={b.name:b for b in donor.data.bones};ta={b.name:b for b in target.data.bones}
    if da.keys()!=ta.keys() or any((da[k].parent.name if da[k].parent else None)!=(ta[k].parent.name if ta[k].parent else None) for k in ta):
        raise ValueError("FBX and target joint names or hierarchy do not match")
    bpy.context.view_layer.update()
    donor_rest={k:donor.matrix_world @ b.matrix_local for k,b in da.items()}
    extent=max((p.translation-q.translation).length for p in target_rest.values() for q in target_rest.values())
    diff=max((donor_rest[k].translation-target_rest[k].translation).length for k in ta)
    if extent<=0 or diff>max(1e-5,extent*0.015):
        raise ValueError(f"FBX rest joint positions do not match target: deviation {diff:.5g}")
    clips=sorted(set(bpy.data.actions)-old_actions,key=lambda ac:ac.name)
    if not 1<=len(clips)<=8:raise ValueError("expected 1–8 FBX clips")
    before=target.animation_data_create()
    target_action=before.action
    target_tracks=[(tr,tr.mute) for tr in before.nla_tracks]
    donor_anim=donor.animation_data_create()
    for tr in donor_anim.nla_tracks:tr.mute=True
    if before.action:before.action=None
    for tr,_ in target_tracks:tr.mute=True
    inverse_rest={k:m.inverted_safe() for k,m in donor_rest.items()}
    inv_target=target.matrix_world.inverted_safe()
    order=sorted(target.pose.bones,key=lambda p:len(p.parent_recursive))
    fps=scene.render.fps
    results=[]
    try:
        for i,clip in enumerate(clips,1):
            start,end=map(float,clip.frame_range)
            if not math.isfinite(start+end) or end-start<1 or end-start>240:
                raise ValueError("FBX clip span outside 1–240 frames")
            donor_anim.action=clip
            if clip.slots:donor_anim.action_slot=clip.slots[0]
            label=f'fbx-{i:02d}-'+re.sub(r'[^a-zA-Z0-9_-]+','-',clip.name.split('|')[-1]).strip('-')[:32]
            action=bpy.data.actions.new(label);before.action=action
            whole=math.ceil(end-start)
            motion=0.0
            for f in range(whole+1):
                frame=min(start+f,end)
                scene.frame_set(int(frame),subframe=frame%1)
                bpy.context.view_layer.update()
                # Capture immutable source deltas before altering the target.
                desired={k:inv_target @ donor.matrix_world @ donor.pose.bones[k].matrix @ inverse_rest[k] @ target_rest[k] for k in ta}
                motion=max(motion,max((desired[k].translation-(inv_target@target_rest[k]).translation).length for k in ta))
                for pb in order:
                    pb.rotation_mode='QUATERNION'
                    pb.matrix=desired[pb.name]
                    bpy.context.view_layer.update()
                    for prop in ('location','rotation_quaternion','scale'):pb.keyframe_insert(data_path=prop,frame=f+1,group=pb.name)
            if motion<max(1e-6,extent*0.0001):raise ValueError('FBX contained no measured joint movement')
            before.action=None
            t=before.nla_tracks.new();t.name=action.name;t.strips.new(action.name,1,action);t.mute=True
            results.append({'clip':action.name,'donor_clip':clip.name,'sampled_frames':whole+1,'max_joint_motion':motion})
    finally:
        before.action=target_action
        for t,m in target_tracks:t.mute=m
        for x in imported:bpy.data.objects.remove(x,do_unlink=True)
        for ac in clips:
            bpy.data.actions.remove(ac,do_unlink=True)
        scene.render.fps=fps
        scene.frame_set(1)
    return {'joints':len(ta),'max_rest_position_delta':diff,'clips':results}
