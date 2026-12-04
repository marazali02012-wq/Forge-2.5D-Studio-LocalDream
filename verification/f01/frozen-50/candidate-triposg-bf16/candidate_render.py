import math,sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector
src,out=sys.argv[sys.argv.index('--')+1:]
out=Path(out)
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path(src).resolve()))
scene=bpy.context.scene
# Photo-facing convention for these stock probe meshes. Apply a camera-review basis in Blender only; no GLB bytes change.
bpy.context.view_layer.update()
points=[o.matrix_world@Vector(v) for o in scene.objects if o.type=='MESH' for v in o.bound_box]
lo=Vector(min(v[i] for v in points) for i in range(3))
hi=Vector(max(v[i] for v in points) for i in range(3))
mid=(lo+hi)/2
rad=max(hi-lo)
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO'
scene.display.shading.color_type='SINGLE'
scene.display.shading.single_color=(.39,.61,.44)
scene.display.shading.show_shadows=True
scene.display.shading.show_cavity=True
scene.display.shading.background_type='WORLD'
scene.world=bpy.data.worlds.new('Backdrop');scene.world.color=(.035,.047,.067)
scene.render.resolution_x=380
scene.render.resolution_y=380
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
bpy.ops.object.camera_add()
camera=bpy.context.object
camera.data.type='ORTHO'
camera.data.ortho_scale=rad*1.18
scene.camera=camera
for name,degrees in [('on',0),('sag',90),('arka',180),('sol',270),('capraz',35)]:
 a=math.radians(degrees)
 camera.location=mid+Vector((math.cos(a)*3,math.sin(a)*3,.26))*rad
 camera.rotation_euler=(mid-camera.location).to_track_quat('-Z','Y').to_euler()
 scene.render.filepath=str(out.resolve()/f'{name}.png')
 bpy.ops.render.render(write_still=True)
