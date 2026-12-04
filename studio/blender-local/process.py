"""Blender-side processing of an explicit self-contained GLB; no template substitution."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Matrix,Vector

def counts(meshes):
    parts=[]
    for obj in meshes:
        m=obj.data
        if any(not math.isfinite(v) for p in m.vertices for v in p.co):
            raise ValueError("non-finite geometry")
        m.calc_loop_triangles()
        parts.append(dict(mesh=obj.name,vertices=len(m.vertices),triangles=len(m.loop_triangles),
                          degenerate=sum(p.area<=1e-14 for p in m.polygons),
                          uv_layers=len(m.uv_layers),color_layers=len(m.color_attributes),
                          materials=len(m.materials)))
    if sum(p['triangles'] for p in parts)<=0:raise ValueError("no surface triangles")
    return parts

def image_info():
    return sorted((im.name,list(im.size),bool(im.packed_file)) for im in bpy.data.images if im.size[0]>0 and im.source!='VIEWER')

def obj_material_textures(directory,meshes):
    # OBJ/MTL can represent a direct base-color texture, not arbitrary node graphs.
    materials={m for o in meshes for m in o.data.materials if m and m.use_nodes}
    possible={}
    for m in sorted(materials,key=lambda x:x.name):
        for node in m.node_tree.nodes:
            if node.type!='BSDF_PRINCIPLED':continue
            links=node.inputs['Base Color'].links
            if len(links)!=1:continue
            origin=links[0].from_node
            if origin.type!='TEX_IMAGE' or not origin.image or not origin.image.packed_file:continue
            data=bytes(origin.image.packed_file.data)
            suffix='.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8') else None
            if suffix:possible.setdefault(m.name.replace(' ','_'),[]).append((suffix,data))
    mtl=directory/'model.mtl'
    if not possible or not mtl.is_file():return []
    blocks=mtl.read_text().split('\nnewmtl ')
    result=[]
    for i in range(1,len(blocks)):
        name=blocks[i].splitlines()[0]
        options=possible.get(name,[])
        if len(options)!=1 or 'map_Kd ' in blocks[i]:continue
        suffix,data=options[0]
        file=f'base-color-{i:03d}'+suffix
        (directory/file).write_bytes(data)
        blocks[i]=blocks[i].rstrip()+'\nmap_Kd '+file+'\n'
        result.append({'material':name,'map':file})
    mtl.write_text('\nnewmtl '.join(blocks))
    return result

def render_device(scene,requested):
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    if requested!='auto':return {'backend':'CPU','devices':[]}
    pref=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA','HIP','ONEAPI','METAL'):
        try:
            pref.compute_device_type=backend
            pref.refresh_devices()
            gpu=[x for x in pref.devices if x.type==backend]
            if not gpu:continue
            for d in pref.devices:d.use=d in gpu
            scene.cycles.device='GPU'
            return {'backend':backend,'devices':[x.name for x in gpu]}
        except (TypeError,RuntimeError,ValueError):continue
    return {'backend':'CPU','devices':[]}

def render_views(meshes,directory,requested):
    scene=bpy.context.scene
    device=render_device(scene,requested)
    bounds=[o.matrix_world @ Vector(v) for o in meshes for v in o.bound_box]
    lo=Vector([min(p[i] for p in bounds) for i in range(3)])
    hi=Vector([max(p[i] for p in bounds) for i in range(3)])
    pivot=(lo+hi)*0.5
    scale=max(hi-lo)
    if scale<=1e-9:raise ValueError("empty world bounds")
    cam=bpy.data.objects.new('Forge QA camera',bpy.data.cameras.new('Forge QA camera'))
    scene.collection.objects.link(cam);scene.camera=cam
    cam.data.type='ORTHO';cam.data.ortho_scale=scale*1.42
    cam.data.clip_end=max(100,scale*12)
    scene.world=bpy.data.worlds.new('Forge studio background')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.43,.47,.56,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
    light=bpy.data.objects.new('Forge QA softbox',bpy.data.lights.new('Forge QA softbox','AREA'))
    scene.collection.objects.link(light)
    light.data.energy=300*scale*scale;light.data.shape='DISK';light.data.size=2*scale
    scene.cycles.samples=6;scene.cycles.use_denoising=False
    scene.render.resolution_x=320;scene.render.resolution_y=320;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    for tag,xy in [('front',(0,-1)),('back',(0,1)),('left',(-1,0)),('right',(1,0))]:
        cam.location=pivot+Vector((*xy,.17))*scale*2.8
        cam.rotation_euler=(pivot-cam.location).to_track_quat('-Z','Y').to_euler()
        light.location=pivot+Vector((xy[0]+.45,xy[1]-.25,1.4))*scale*1.8
        light.rotation_euler=(pivot-light.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(directory/(tag+'.png'))
        try:bpy.ops.render.render(write_still=True)
        except RuntimeError:
            if scene.cycles.device!='GPU':raise
            scene.cycles.device='CPU';device={**device,'fallback':'GPU renderer failed; CPU rendered remaining views'}
            bpy.ops.render.render(write_still=True)
    return device

def main():
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--triposr-axis',action='store_true')
    p.add_argument('--motion-fbx',type=Path)
    p.add_argument('--repair',action='store_true');p.add_argument('--uv',action='store_true')
    p.add_argument('--views',action='store_true');p.add_argument('--render-device',choices=['auto','cpu'],default='auto')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(a.input),import_pack_images=True)
    scene=bpy.context.scene
    meshes=[o for o in scene.objects if o.type=='MESH']
    bones=[(o.name,len(o.data.bones)) for o in scene.objects if o.type=='ARMATURE']
    actions=sorted(x.name for x in bpy.data.actions)
    transferred=None
    if a.motion_fbx:
        targets=[o for o in scene.objects if o.type=='ARMATURE']
        if len(targets)!=1:raise ValueError("motion transfer requires a single target armature")
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from motion_transfer import attach_motion
        transferred=attach_motion(a.motion_fbx,targets[0])
        actions+= [x['clip'] for x in transferred['clips']]
    if a.triposr_axis:
        if bones or actions or len(meshes)!=1:
            raise ValueError("TripoSR frame correction applies only to the raw static single mesh")
        # The existing adaptive rig maps raw coordinates (x,y,z) to (y,z,x).
        # The Blender glTF importer already maps (x,y,z) to (x,-z,y).
        correction=Matrix(((0,0,1,0),(-1,0,0,0),(0,-1,0,0),(0,0,0,1)))
        obj=meshes[0]
        transform=correction @ obj.matrix_world.copy()
        obj.parent=None
        obj.matrix_world=Matrix.Identity(4)
        obj.data.transform(transform)
        obj.data.update()
        bpy.context.view_layer.update()
    before=counts(meshes)
    if (a.repair or a.uv) and (bones or actions or any(o.data.shape_keys for o in meshes)):
        raise ValueError("topology/UV modifications are not applied to animated or skinned assets")
    if a.repair:
        for o,m in zip(meshes,before):
            if not m['degenerate']:continue
            bm=bmesh.new()
            try:
                bm.from_mesh(o.data)
                bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<=1e-14],context='FACES_ONLY')
                bm.to_mesh(o.data);o.data.update()
            finally:bm.free()
    if a.uv:
        for o in meshes:
            if o.data.uv_layers:continue
            bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True);bpy.context.view_layer.objects.active=o
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            if 'FINISHED' not in bpy.ops.uv.smart_project():raise RuntimeError("automatic UV failed")
            bpy.ops.object.mode_set(mode='OBJECT')
    # Blender's GLB importer parents skin meshes to the armature object.
    # Keep the deform modifier but restore a root mesh as required by glTF.
    # Do not flatten animated meshes or parent-to-bone accessories.
    detached=[]
    for obj in meshes:
        if (obj.parent and obj.parent.type=='ARMATURE' and obj.parent_type=='OBJECT'
                and not obj.animation_data and any(m.type=='ARMATURE' and m.object==obj.parent for m in obj.modifiers)):
            world=obj.matrix_world.copy()
            obj.parent=None
            obj.matrix_world=world
            detached.append(obj.name)
    bpy.context.view_layer.update()
    after=counts(meshes)
    if not a.repair and sum(x['triangles'] for x in before)!=sum(x['triangles'] for x in after):
        raise ValueError("unexpected topology change")
    o=a.out
    if 'FINISHED' not in bpy.ops.export_scene.gltf(filepath=str(o/'model.glb'),export_format='GLB',export_animations=bool(actions)):
        raise RuntimeError("GLB export failed")
    # Blender's glTF importer mutes NLA strips. FBX exports only enabled takes.
    tracks=[(track,track.mute) for obj in scene.objects if obj.animation_data for track in obj.animation_data.nla_tracks]
    try:
        for track,_ in tracks:track.mute=False
        if 'FINISHED' not in bpy.ops.export_scene.fbx(filepath=str(o/'model.fbx'),path_mode='COPY',embed_textures=True,
                add_leaf_bones=False,bake_anim=bool(actions),bake_anim_use_nla_strips=True,
                bake_anim_use_all_actions=False,axis_forward='-Z',axis_up='Y'):
            raise RuntimeError("FBX export failed")
    finally:
        for track,old in tracks:track.mute=old
    if 'FINISHED' not in bpy.ops.wm.obj_export(filepath=str(o/'model.obj'),export_uv=True,
            export_normals=True,export_colors=True,export_materials=True,path_mode='COPY'):
        raise RuntimeError("OBJ export failed")
    obj_maps=obj_material_textures(o,meshes)
    # OBJ is a static exchange mesh. It does not carry the skeleton or animation.
    output={'blender':bpy.app.version_string,'before':before,'after':after,'armatures':bones,'import_actions':actions,'root_skin_meshes':detached,'triposr_axis_corrected':a.triposr_axis,
            'images':image_info(),'fbx_motion':transferred,'obj_carries_animation':False,'obj_base_color_maps':obj_maps,'render':None}
    if a.views:output['render']=render_views(meshes,o,a.render_device)
    (o/'blender.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__':main()
