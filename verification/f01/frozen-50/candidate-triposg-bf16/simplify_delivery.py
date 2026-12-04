"""Simplify the real generated surface for stock editor validation; no invented geometry."""
import sys,json
from pathlib import Path
import bpy
raw, dst = map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(raw.resolve()))
objects=[o for o in bpy.context.scene.objects if o.type=='MESH']
assert len(objects)==1
obj=objects[0];bpy.context.view_layer.objects.active=obj;obj.select_set(True)
before=len(obj.data.polygons)
mod=obj.modifiers.new('Forge QA delivery simplification','DECIMATE');mod.decimate_type='COLLAPSE';mod.ratio=min(1,32000/before);mod.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=mod.name)
for f in obj.data.polygons:f.use_smooth=True
obj.data.update()
bpy.ops.export_scene.gltf(filepath=str(dst.resolve()),export_format='GLB',use_selection=True,export_materials='EXPORT',export_normals=True)
print(json.dumps({'before':before,'after':len(obj.data.polygons),'vertices':len(obj.data.vertices),'bytes':dst.stat().st_size},indent=2))
