from pathlib import Path
from mathutils import Matrix,Vector
import bpy,sys,math
out,src,prefix=sys.argv[sys.argv.index("--")+1:];out=Path(out)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=src)
objs=[o for o in bpy.context.scene.objects if o.type=="MESH"];assert objs
fix=Matrix(((0.,0.,1.,0.),(-1.,0.,0.,0.),(0.,-1.,0.,0.),(0.,0.,0.,1.)))
for o in objs:
 m=o.matrix_world.copy();o.parent=None;o.matrix_world=fix@m
bpy.context.view_layer.update()
bounds=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
lo,hi=[Vector(f(v[i] for v in bounds) for i in range(3)) for f in (min,max)];center=(lo+hi)*.5;scale=2/max(hi-lo)
for o in objs:o.location=(o.location-center)*scale;o.scale*=scale
s=bpy.context.scene;s.render.engine="BLENDER_WORKBENCH";w=s.display.shading
w.light="STUDIO";w.color_type="VERTEX";w.show_shadows=True;w.show_cavity=True;w.cavity_type="BOTH";w.background_type="WORLD"
s.world=bpy.data.worlds.new("Backdrop");s.world.color=(.12,.12,.12)
s.render.resolution_x=315;s.render.resolution_y=320;s.render.resolution_percentage=100
bpy.ops.object.camera_add();c=bpy.context.object;c.data.type="ORTHO";c.data.ortho_scale=2.55;s.camera=c
for name,deg in [("front",0),("right",90),("back",180),("left",270),("oblique",40)]:
 a=math.radians(deg);c.location=(4*math.sin(a),-4*math.cos(a),.62 if name=="oblique" else .23);c.rotation_euler=(-c.location).to_track_quat("-Z","Y").to_euler()
 s.render.filepath=str(out/f"{prefix}-{name}.png");bpy.ops.render.render(write_still=True)
