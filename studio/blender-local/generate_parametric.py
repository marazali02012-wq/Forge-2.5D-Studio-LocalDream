"""Forge experimental, original modular mascot pipeline. Run inside Blender.

blender -b --factory-startup --python-exit-code 1 -t 2 --python generate_parametric.py -- --recipes recipes.json --out artifacts --views
"""
import argparse, json, math, os, time, sys, resource
from pathlib import Path

import bpy
from mathutils import Vector

def arg():
    p=argparse.ArgumentParser()
    p.add_argument('--recipes',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--id',action='append')
    p.add_argument('--views',action='store_true')
    return p.parse_args(sys.argv[sys.argv.index('--')+1:])

def set_active(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); bpy.context.view_layer.objects.active=ob

def mat(name, color, metallic=0):
    rgb=[int(color[i:i+2],16)/255 for i in (0,2,4)]
    def linear(x):return x/12.92 if x<=0.04045 else ((x+.055)/1.055)**2.4
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color=(*map(linear,rgb),1); n.inputs['Base Color'].default_value=m.diffuse_color
    n.inputs['Metallic'].default_value=metallic; n.inputs['Roughness'].default_value=.42
    return m

class Model:
    def __init__(self,r):
        self.r=r; self.h=float(r['height']);self.w=float(r['width'])
        self.bones=[];self.parts=[]
        self.col=mat('Enamel',r['color'],.25);self.lit=mat('Accent',r['accent'],.1)
        self.dark=mat('Graphite','1e2732',.45);self.pale=mat('Ceramic','e0eced',.16)
        self.bio=mat('Glazing','4aa7a2',.25)
    def xyz(self, a):
        return (a[0]*self.w,a[1],a[2]*self.h)
    def bone(self, name, head, tail, parent=None):
        self.bones.append((name,self.xyz(head),self.xyz(tail),parent))
    def make_rig(self):
        b=self.bone
        b('Root',(0,0,.04),(0,0,.24))
        b('Pelvis',(0,0,.92),(0,0,1.12),'Root')
        b('Spine',(0,0,1.1),(0,0,1.34),'Pelvis')
        b('Chest',(0,0,1.34),(0,0,1.64),'Spine')
        b('Neck',(0,0,1.64),(0,0,1.79),'Chest')
        b('Head',(0,0,1.79),(0,0,2.08),'Neck')
        for side,s in [('L',-1),('R',1)]:
            n=lambda k: k+'.'+side
            b(n('Clavicle'),(.05*s,0,1.56),(.32*s,0,1.56),'Chest')
            b(n('UpperArm'),(.32*s,0,1.56),(.49*s,0,1.3),n('Clavicle'))
            b(n('Forearm'),(.49*s,0,1.3),(.6*s,0,1.07),n('UpperArm'))
            b(n('Hand'),(.6*s,0,1.07),(.65*s,0,.97),n('Forearm'))
            b(n('Fingers'),(.65*s,0,.97),(.66*s,0,.87),n('Hand'))
            b(n('Thigh'),(.17*s,0,.97),(.19*s,0,.59),'Pelvis')
            b(n('Shin'),(.19*s,0,.59),(.21*s,0,.22),n('Thigh'))
            b(n('Foot'),(.21*s,0,.22),(.21*s,-.14,.11),n('Shin'))
            b(n('Toe'),(.21*s,-.14,.11),(.21*s,-.27,.11),n('Foot'))
            b(n('Heel'),(.21*s,0,.22),(.21*s,.15,.105),n('Foot'))
        a=bpy.data.armatures.new('Forge26')
        rig=bpy.data.objects.new('Forge26',a);bpy.context.collection.objects.link(rig)
        set_active(rig);bpy.ops.object.mode_set(mode='EDIT')
        for name,head,tail,parent in self.bones:
            e=a.edit_bones.new(name); e.head=head; e.tail=tail
            if parent:e.parent=a.edit_bones[parent]
        bpy.ops.object.mode_set(mode='OBJECT')
        assert len(a.bones)==26
        self.rig=rig
    def part(self,name,loc,dims,material,bone,shape='box',angles=None):
        if shape=='box':bpy.ops.mesh.primitive_cube_add(size=2)
        elif shape=='sphere':bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6)
        elif shape=='gem':bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1)
        elif shape=='ring':bpy.ops.mesh.primitive_torus_add(major_segments=16,minor_segments=6,major_radius=.8,minor_radius=.12)
        else:bpy.ops.mesh.primitive_cone_add(vertices=10,radius1=1,radius2=(.64 if shape=='barrel' else 0),depth=2)
        o=bpy.context.object;o.name=name;o.location=self.xyz(loc)
        o.scale=(dims[0]*self.w,dims[1],dims[2]*self.h)
        if angles:o.rotation_euler=angles
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        if shape=='box':
            bevel=o.modifiers.new('Rounded manufactured edges','BEVEL');bevel.width=min(dims)*.22;bevel.segments=1
            bpy.ops.object.modifier_apply(modifier=bevel.name)
        o.data.materials.append(material)
        vg=o.vertex_groups.new(name=bone);vg.add(list(range(len(o.data.vertices))),1.0,'REPLACE')
        self.parts.append(o)
        return o
    def segment(self,name,head,tail,radius,depth,material,bone,shape='barrel'):
        p=Vector(self.xyz(head));q=Vector(self.xyz(tail))
        v=q-p; mid=(q+p)*.5
        return self.part(name,(mid.x/self.w,mid.y,mid.z/self.h),
                         (radius,depth,v.length*.53/self.h),material,bone,shape,
                         v.to_track_quat('Z','Y').to_euler())
    def sculpt(self):
        p=self.part;c,d,a,w,v=self.col,self.dark,self.lit,self.pale,self.bio
        f=self.r['form']; hood=f in {'fins','leaves','halo'}
        p('Waist',(0,0,1.045),(.29,.17,.16),d,'Pelvis')
        p('Belt',(0,-.025,1.015),(.31,.177,.068),c,'Pelvis')
        p('Chest shell',(0,0,1.405),(.34,.213,.24),c,'Chest','sphere' if hood else 'box')
        p('Chest inlay',(0,-.21,1.41),(.21,.043,.13),d,'Chest','box')
        p('Power jewel',(0,-.253,1.435),(.104,.045,.095),a,'Chest','gem')
        for i in range(-2,3):p('Rib %d'%i,(.055*i,-.213,1.255),(.018,.026,.052),w,'Chest')
        p('Neck mount',(0,0,1.68),(.091,.085,.09),d,'Neck','barrel')
        p('Mask shell',(0,0,1.906),(.26,.175,.22),c,'Head','sphere' if hood else 'box')
        p('Face plate',(0,-.165,1.9),(.217,.063,.139),d,'Head')
        for right in (-1,1):
            p('Lens '+str(right),(.103*right,-.223,1.923),(.064,.024,.048),a,'Head','sphere')
            p('Housing '+str(right),(.26*right,.012,1.905),(.061,.088,.105),w,'Head','sphere')
        p('Chin stand',(0,-.194,1.81),(.104,.043,.042),w,'Head')
        for s,n in [(-1,'L'),(1,'R')]:
            u='UpperArm.'+n;l='Forearm.'+n;hand='Hand.'+n
            t='Thigh.'+n;sh='Shin.'+n;foot='Foot.'+n
            p('Shoulder '+n,(.34*s,0,1.542),(.148,.14,.145),a if f=='crystals' else c,u,'gem' if f in ('crystals','shield') else 'sphere')
            self.segment('Upper arm '+n,(.34*s,0,1.52),(.48*s,0,1.33),.096,.105,c,u)
            p('Elbow '+n,(.49*s,0,1.30),(.078,.078,.082),d,l,'sphere')
            self.segment('Forearm shell '+n,(.49*s,0,1.28),(.6*s,-.01,1.08),.099,.106,c,l)
            p('Glove '+n,(.64*s,-.017,1.008),(.077,.084,.087),d,hand)
            p('Knuckles '+n,(.651*s,-.071,.964),(.073,.05,.047),a,'Fingers.'+n)
            self.segment('Upper leg '+n,(.17*s,0,.966),(.19*s,0,.62),.119,.141,c,t)
            p('Kneepad '+n,(.19*s,-.093,.59),(.098,.082,.09),a,sh,'gem' if f=='crystals' else 'box')
            self.segment('Shin shell '+n,(.19*s,0,.56),(.21*s,0,.238),.095,.113,c,sh)
            p('Boot '+n,(.21*s,-.061,.135),(.126,.187,.095),d,foot)
            p('Toe cap '+n,(.21*s,-.193,.135),(.119,.114,.082),a,'Toe.'+n)
            p('Spur '+n,(.21*s,.093,.127),(.1,.058,.068),c,'Heel.'+n)
        if f=='antenna':
            for s in (-1,1):
                self.segment('Aerial',(.143*s,0,2.047),(.28*s,.023,2.329),.022,.022,d,'Head')
                p('Aerial lamp',(.28*s,.023,2.329),(.056,.056,.058),a,'Head','sphere')
            p('Rear beacon',(0,.22,1.46),(.19,.101,.17),a,'Chest','box')
        elif f=='shield':
            for s in (-1,1):p('Shoulder bulwark',(.39*s,0,1.57),(.19,.181,.18),w,('UpperArm.L' if s<0 else 'UpperArm.R'),'box')
            p('Shield face',(-.59,-.14,1.28),(.224,.07,.34),w,'Forearm.L','box')
            p('Shield stripe',(-.61,-.211,1.30),(.13,.027,.255),a,'Forearm.L','gem')
        elif f=='tank':
            for s in (-1,1):
                p('Pressure cylinder',(.18*s,.219,1.52),(.135,.139,.31),a,'Chest','barrel')
                p('Tank lid',(.18*s,.219,1.846),(.064,.069,.055),w,'Chest','barrel')
            p('Pressure chamber',(0,-.218,1.902),(.203,.042,.113),v,'Head','sphere')
        elif f=='fins':
            for s,n in [(-1,'L'),(1,'R')]:
                p('Aerodynamic calf blade',(.327*s,.016,.43),(.089,.084,.29),a,'Shin.'+n,'gem',(0,-s*.33,0))
                p('Rear steering blade',(.213*s,.265,1.43),(.088,.13,.42),w,'Chest','gem',(0,s*.31,0))
        elif f=='hammer':
            self.segment('Tool shaft',(.65,0,.765),(.69,0,1.35),.045,.043,d,'Hand.R')
            p('Forge mallet',(.705,0,1.343),(.16,.137,.125),a,'Hand.R','box')
            p('Mallet face',(.808,-.007,1.346),(.065,.144,.14),w,'Hand.R')
        elif f=='crystals':
            for i in (-1,0,1):
                p('Ice crown',(.13*i,.019,2.12+(.07 if i==0 else 0)),(.09,.063,.23),a,'Head','gem',(0,i*.37,0))
            for i in (-1,1):p('Ice thrust pack',(.21*i,.228,1.45),(.11,.099,.36),v,'Chest','gem',(0,i*.35,0))
        elif f=='leaves':
            for i in (-1,0,1):
                p('Leaf sail',(.23*i,.19,1.74+(.12 if i==0 else 0)),(.125,.043,.33),a,'Chest','gem',(.15,i*.59,0))
            p('Seed lantern',(-.65,-.001,.843),(.103,.105,.12),w,'Hand.L','sphere')
            p('Seed light',(-.65,-.088,.843),(.076,.042,.07),a,'Hand.L','gem')
        elif f=='satchel':
            p('Post satchel',(.324,.012,1.046),(.204,.183,.228),a,'Pelvis')
            p('Envelope face',(.348,-.171,1.091),(.142,.035,.092),w,'Pelvis')
            p('Asymmetric cap',(.014,-.046,2.079),(.25,.246,.054),w,'Head')
            p('Postal flag',(.4,.186,1.49),(.106,.032,.099),a,'Chest')
        elif f=='halo':
            p('Halo',(0,.147,2.145),(.435,.37,.42),a,'Head','ring',(math.pi/2,0,0))
            p('Resonator',(0,.25,1.42),(.392,.107,.368),v,'Chest','ring',(math.pi/2,0,0))
        elif f=='drill':
            p('Motor housing',(.63,0,1.12),(.19,.167,.173),w,'Forearm.R','sphere')
            self.segment('Drill spindle',(.63,-.087,1.1),(.63,-.52,1.1),.15,.156,a,'Hand.R','cone')
            p('Counterweight',(-.33,.198,1.36),(.15,.15,.27),a,'Chest','barrel')
        bpy.ops.object.select_all(action='DESELECT')
        for o in self.parts:o.select_set(True)
        bpy.context.view_layer.objects.active=self.parts[0]
        bpy.ops.object.join()
        m=bpy.context.object;m.name=self.r['id']+'-Skin'
        arm=m.modifiers.new('Forge26 Skin','ARMATURE');arm.object=self.rig
        self.mesh=m
        assert len(m.data.uv_layers)>0 and len(m.data.polygons)>100
        assert all(len(v.groups)==1 and abs(v.groups[0].weight-1)<1e-6 for v in m.data.vertices)
    def animate(self):
        rig=self.rig
        rig.animation_data_create()
        self.actions={}
        for title,last in [('walk',25),('attack',25),('hurt',17),('death',35)]:
            sc=bpy.context.scene;sc.frame_set(1)
            action=bpy.data.actions.new(title)
            rig.animation_data.action=action
            self.actions[title]=action
            for frame in sorted(set([1,7,13,19,last] if last>=19 else [1,5,10,last])):
                t=(frame-1)/(last-1)
                poses={};shift=(0,0,0)
                if title=='walk':
                    q=math.sin(2*math.pi*t)
                    poses={'Thigh.L':(.48*q,0,0),'Thigh.R':(-.48*q,0,0),'Shin.L':(.58*max(0,-q),0,0),'Shin.R':(.58*max(0,q),0,0),'UpperArm.L':(-.35*q,0,0),'UpperArm.R':(.35*q,0,0),'Chest':(0,0,.09*q)}
                    shift=(0,.05*abs(q),0)
                elif title=='attack':
                    q=math.sin(math.pi*t)**2
                    poses={'UpperArm.R':(-1.24*q,.18*q,-.28*q),'Forearm.R':(-.77*q,0,0),'Chest':(.19*q,0,-.42*q),'Head':(-.13*q,0,.19*q),'Thigh.R':(-.2*q,0,0)}
                    shift=(0,0,-.12*q)
                elif title=='hurt':
                    q=math.sin(math.pi*t)**2
                    poses={'Chest':(-.29*q,0,.16*q),'Head':(.34*q,0,-.18*q),'UpperArm.L':(.42*q,0,.21*q),'UpperArm.R':(.35*q,0,-.24*q),'Shin.L':(.2*q,0,0)}
                    shift=(0,-.065*q,.105*q)
                elif title=='death':
                    q=max(0,(t-.1)/.9)
                    poses={'Root':(math.pi/2*q,0,.33*q),'Chest':(.26*math.sin(math.pi*t),0,0),'UpperArm.L':(.52*q,0,.44*q),'UpperArm.R':(-.57*q,0,-.28*q),'Thigh.L':(.39*q,0,0)}
                    shift=(0,.31*q,.10*q)
                for pb in rig.pose.bones:
                    pb.rotation_mode='XYZ'
                    pb.rotation_euler=poses.get(pb.name,(0,0,0));pb.location=shift if pb.name=='Root' else (0,0,0)
                    pb.keyframe_insert('rotation_euler',frame=frame,group=pb.name)
                    if pb.name=='Root':pb.keyframe_insert('location',frame=frame,group=pb.name)
            rig.animation_data.action=None
            track=rig.animation_data.nla_tracks.new();track.name=title
            strip=track.strips.new(title,1,action);strip.name=title
        rig.animation_data.action=None
        for tr in rig.animation_data.nla_tracks:tr.mute=True
        sc.frame_set(1)
    def export(self, out):
        rig=self.rig;m=self.mesh
        set_active(rig);m.select_set(True)
        for tr in rig.animation_data.nla_tracks:tr.mute=False
        glb=out/(self.r['id']+'.glb')
        bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,
                                  export_animations=True,export_animation_mode='NLA_TRACKS')
        # Explicit animation takes (FBX actions) and material-free OBJ limitations documented separately.
        bpy.ops.export_scene.fbx(filepath=str(out/(self.r['id']+'.fbx')),use_selection=True,
                                 add_leaf_bones=False,bake_anim=True,bake_anim_use_nla_strips=True,
                                 bake_anim_use_all_actions=False,path_mode='AUTO')
        for tr in rig.animation_data.nla_tracks:tr.mute=True
        for pb in rig.pose.bones:pb.rotation_euler=(0,0,0);pb.location=(0,0,0)
        bpy.context.scene.frame_set(1);set_active(m)
        bpy.ops.wm.obj_export(filepath=str(out/(self.r['id']+'.obj')),export_selected_objects=True,
                              export_triangulated_mesh=True,export_materials=True)
        return glb
    def views(self, out):
        sc=bpy.context.scene
        sc.render.engine='BLENDER_WORKBENCH';sc.render.resolution_x=180;sc.render.resolution_y=190
        sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
        sc.display.shading.light='STUDIO';sc.display.shading.color_type='MATERIAL'
        sc.display.shading.show_shadows=True;sc.display.shading.show_cavity=True;sc.display.shading.cavity_type='BOTH'
        sc.display.shading.background_type='WORLD';sc.world=bpy.data.worlds.new('QA backdrop');sc.world.color=(.055,.066,.083)
        sc.view_settings.view_transform='Standard'
        camd=bpy.data.cameras.new('QA-Ortho');camera=bpy.data.objects.new('QA-Ortho',camd)
        sc.collection.objects.link(camera);sc.camera=camera;camd.type='ORTHO';camd.ortho_scale=2.87
        target=Vector((0,0,1.25*self.h))
        for n,angle in [('front',0),('right',90),('back',180),('left',270)]:
            a=math.radians(angle);camera.location=(4*math.sin(a),-4*math.cos(a),2.35)
            camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
            sc.render.filepath=str(out/(n+'.png'));bpy.ops.render.render(write_still=True)
        camera.location=(1.65,-3.7,2.3)
        camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
        for title,frame in [('walk',7),('attack',13),('hurt',10),('death',33)]:
            self.rig.animation_data.action=self.actions[title]
            sc.frame_set(frame)
            # Reframe the QA camera only; animation/keyframes exported unchanged.
            ev=self.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
            pts=[ev.matrix_world @ Vector(v) for v in ev.bound_box]
            center=Vector([(min(p[i] for p in pts)+max(p[i] for p in pts))*.5 for i in range(3)])
            camera.location=center + Vector((2.0,-3.8,1.8))
            camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
            sc.render.filepath=str(out/('motion-'+title+'.png'));bpy.ops.render.render(write_still=True)
        self.rig.animation_data.action=None
        sc.frame_set(1)
def main():
    opt=arg();opt.out=opt.out.resolve()
    recipes=json.loads(opt.recipes.read_text())
    for r in recipes:
        if opt.id and r['id'] not in opt.id:continue
        assert r['id'].replace('-','').isalnum() and .7 <= r['height'] <= 1.3 and .7 <= r['width'] <= 1.6
        wall=time.monotonic();cpu=time.process_time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps=24
        root=opt.out/r['id'];root.mkdir(exist_ok=True,parents=True)
        model=Model(r);model.make_rig();model.sculpt();model.animate();model.export(root)
        model.mesh.data.calc_loop_triangles()
        report={'id':r['id'],'form':r['form'],'mode':'original-parametric-not-image-reconstruction',
                'blender':list(bpy.app.version),'device':'CPU mesh, no inference',
                'vertices':len(model.mesh.data.vertices),'triangles':len(model.mesh.data.loop_triangles),
                'bones':len(model.rig.data.bones),'uv_layers':len(model.mesh.data.uv_layers),
                'export_wall_s':round(time.monotonic()-wall,3),'export_cpu_s':round(time.process_time()-cpu,3)}
        if opt.views:model.views(root)
        report.update(wall_s=round(time.monotonic()-wall,3),cpu_s=round(time.process_time()-cpu,3),
                      process_peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2))
        (root/'report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
