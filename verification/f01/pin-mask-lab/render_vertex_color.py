"""Render GLB-derived views in Blender at fixed elevation and scale per object."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

src,out,base=map(Path,sys.argv[sys.argv.index("--")+1:])
import struct,json
raw=base.read_bytes()
g=json.loads(raw[20:20+struct.unpack_from("<I",raw,12)[0]])
p=g["accessors"][g["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
fixed=max(b-a for a,b in zip(p["min"],p["max"]))
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src.resolve()))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if not meshes:
    raise RuntimeError("No real GLB mesh")
# glTF import maps numeric Y-up to Blender Z-up. Undo that import-only axis mapping:
# TripoSR internally emits a Z-up frame. This is for viewing, never re-exported.
for o in meshes:
    o.matrix_world=Matrix.Rotation(-math.pi/2,4,"X") @ o.matrix_world
bpy.context.view_layer.update()
for obj in meshes:
    colors=list(obj.data.color_attributes)
    if not colors:
        raise RuntimeError("Missing actual imported color attribute")
    attr=colors[0].name
    mat=bpy.data.materials.new("Stored vertex colors (unlit diagnostic)")
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.clear()
    color=nt.nodes.new("ShaderNodeVertexColor")
    color.layer_name=attr
    emit=nt.nodes.new("ShaderNodeEmission")
    outnode=nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(color.outputs["Color"],emit.inputs["Color"])
    nt.links.new(emit.outputs[0],outnode.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
pts=[o.matrix_world @ Vector(v) for o in meshes for v in o.bound_box]
lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)))
hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
centre=(lo+hi)/2
extent=fixed
if extent<=0:
    raise RuntimeError("Zero bounds")
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=24
scene.cycles.use_denoising=False
scene.render.threads_mode="FIXED"
scene.render.threads=2
scene.render.resolution_x=360
scene.render.resolution_y=420
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGBA"
scene.render.film_transparent=True
scene.world=bpy.data.worlds.new("Neutral")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.21,.23,.27,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.46
for name,dir,power in [("key",(2,-3,5),390),("fill",(-3,2,3),280),("rim",(3,3,2),220)]:
    l=bpy.data.lights.new(name,"AREA")
    l.energy=power*extent*extent
    l.shape="DISK"
    l.size=extent*3
    o=bpy.data.objects.new(name,l)
    scene.collection.objects.link(o)
    o.location=centre+Vector(dir)*extent
    o.rotation_euler=(centre-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new("Five orthographic angles")
cam.type="ORTHO"
cam.ortho_scale=1.45*extent
o=bpy.data.objects.new("cam",cam)
scene.collection.objects.link(o)
scene.camera=o
scene.view_settings.view_transform="Standard"
for label,az in [("xplus",0)]:
    a=math.radians(az)
    o.location=centre+Vector((math.cos(a),math.sin(a),.12))*extent*4
    o.rotation_euler=(centre-o.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str((out/(label+".png")).resolve())
    bpy.ops.render.render(write_still=True)


