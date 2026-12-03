import bpy,math,sys,json
from mathutils import Vector, Matrix
from pathlib import Path
out,src,label,front,variant=sys.argv[sys.argv.index("--")+1:]
out=Path(out);out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if variant=="stock-aligned":
 fix=Matrix(((0.,0.,1.,0.),(-1.,0.,0.,0.),(0.,-1.,0.,0.),(0.,0.,0.,1.)))
 for o in objs:
  mw=o.matrix_world.copy();o.parent=None;o.matrix_world=fix@mw
 bpy.context.view_layer.update()
bounds=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
lo,hi=[Vector(f(v[i] for v in bounds) for i in range(3)) for f in (min,max)]
center=(lo+hi)*.5
scale=2/max(hi-lo)
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
 mw=o.matrix_world.copy();o.parent=None;o.matrix_world=mw;o.location=(o.location-center)*scale;o.scale*=scale
 o.select_set(True)
bpy.context.view_layer.objects.active=objs[0]
def stats(o):
 o.data.calc_loop_triangles();return dict(vertices=len(o.data.vertices),triangles=len(o.data.loop_triangles),color=bool(o.data.color_attributes),uv=bool(o.data.uv_layers))
before=[stats(o) for o in objs]
if variant=="mobile":
 ratio=min(1,36000/sum(v["triangles"] for v in before))
 for o in objs:
  bpy.context.view_layer.objects.active=o
  m=o.modifiers.new("Bounded QA-only triangle reduction","DECIMATE");m.ratio=ratio
  bpy.ops.object.modifier_apply(modifier=m.name)
 bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
 for o in objs:
  for poly in o.data.polygons: poly.use_smooth=True
 bpy.ops.export_scene.gltf(filepath=str(out/f"{label}-mobile.glb"),export_format="GLB",use_selection=True)
after=[stats(o) for o in objs]
(out/f"{label}-mesh.json").write_text(json.dumps(dict(before=before,after=after,source_dimensions=list(hi-lo),front_deg=float(front)))+"\n")
