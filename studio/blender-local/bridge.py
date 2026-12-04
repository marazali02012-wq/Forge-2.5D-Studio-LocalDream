"""Opt-in local TripoSR → Blender bridge, or conversion of a self-contained GLB."""
import argparse,hashlib,json,os,resource,shutil,struct,subprocess,sys,tempfile,time
from pathlib import Path

HERE=Path(__file__).resolve().parent
MANAGER=HERE.parent/'local-hybrid'/'manager.py'
LIMIT=100*1024**2
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def glb(path):
    n=path.stat().st_size
    if not 20<n<=LIMIT:raise ValueError("GLB size outside 20 bytes–100 MiB")
    with path.open('rb') as f:
        if struct.unpack('<4sII',f.read(12))!=(b'glTF',2,n):raise ValueError("expected a complete glTF 2 GLB")
        size,tag=struct.unpack('<I4s',f.read(8))
        if tag!=b'JSON' or not 0<size<=min(n-20,16*1024**2):raise ValueError("invalid GLB JSON chunk")
        j=json.loads(f.read(size))
    for item in (*j.get('buffers',[]),*j.get('images',[])):
        uri=item.get('uri')
        if uri is not None and (not isinstance(uri,str) or not uri.startswith('data:')):
            raise ValueError("external GLB references are not accepted")
    if not j.get('meshes'):raise ValueError("missing GLB geometry")
    return {'clips':sorted(x.get('name','') for x in j.get('animations',[])),
            'skin_joint_counts':sorted(len(s['joints']) for s in j.get('skins',[])),
            'embedded_images':len(j.get('images',[])), 'bytes':n,'sha256':digest(path)}

def call(argv, timeout):
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    start=time.monotonic()
    subprocess.run(argv, check=True,timeout=timeout)
    a=resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'wall_seconds':round(time.monotonic()-start,4),
            'child_cpu_seconds':round(a.ru_utime-b.ru_utime+a.ru_stime-b.ru_stime,4),
            'max_child_rss_so_far_kib':a.ru_maxrss}

def verify_exports(out,source,extra_clips=()):
    result=glb(out/'model.glb')
    if source['skin_joint_counts']!=result['skin_joint_counts'] or sorted([*source['clips'],*extra_clips])!=result['clips']:
        raise ValueError(f"round-trip changed skin or clip identity: {source} versus {result}")
    if source['embedded_images'] and result['embedded_images']<source['embedded_images']:
        raise ValueError("round-trip dropped an embedded image")
    with (out/'model.fbx').open('rb') as f:
        if f.read(18)!=b'Kaydara FBX Binary':raise ValueError("invalid FBX export")
    with (out/'model.obj').open('rb') as f:
        if not any(line.startswith(b'f ') for line in f):raise ValueError("missing OBJ faces")
    return result

def run(a):
    blender=shutil.which(a.blender)
    if not blender:raise FileNotFoundError("Install Blender 4.5 LTS or set --blender to the executable")
    version=subprocess.check_output([blender,'--version'],text=True,timeout=15).splitlines()[0]
    tokens=version.split()
    if len(tokens)<2 or tokens[0]!='Blender' or not (4,3)<=tuple(map(int,tokens[1].split('.')[:2]))<(5,0):
        raise ValueError("supported Blender version: 4.3–4.5 LTS")
    out=a.output.resolve()
    if out.exists():raise FileExistsError("refusing to replace an output directory")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.forge-blender-',dir=out.parent) as tmp:
        root=Path(tmp);stage=root/'output';stage.mkdir()
        metrics={};kind='existing_glb';original_input=None
        if a.command=='parametric':
            choices={row['id'] for row in json.loads((HERE/'recipes.json').read_text())}
            if a.recipe not in choices:raise ValueError("unknown bundled character recipe")
            cmd=[blender,'--background','--factory-startup','--disable-autoexec','--threads',str(a.threads),
                 '--python-exit-code','9','--python',str(HERE/'generate_parametric.py'),'--','--recipes',
                 str(HERE/'recipes.json'),'--out',str(root),'--id',a.recipe]
            if a.views:cmd.append('--views')
            metrics['blender']=call(cmd,600)
            model=root/a.recipe
            target=glb(model/(a.recipe+'.glb'))
            if target['skin_joint_counts']!=[26] or target['clips']!=['attack','death','hurt','walk']:
                raise ValueError("parametric skeleton or four motion clips failed validation")
            if not all((model/(a.recipe+'.'+e)).stat().st_size>100 for e in ('fbx','obj')):
                raise ValueError("missing parametric FBX/OBJ output")
            (model/'bridge.json').write_text(json.dumps({'source_type':'original_parametric','output_glb':target,
                 'blender_cli':version,'metrics':metrics,'format_limits':{'obj':'static geometry only'}},indent=2)+"\n")
            if out.exists():raise FileExistsError("output became occupied")
            model.rename(out)
            print(out)
            return
        if a.command=='reconstruct':
            kind='fresh_triposr'
            ai=root/'triposr'
            cmd=[sys.executable,str(MANAGER),'--runtime',str(a.runtime.resolve()),'--image',str(a.image.resolve()),
                 '--output',str(ai),'--device',a.device,'--resolution',str(a.resolution),'--threads',str(a.threads)]
            if a.gpu_python:cmd+=['--gpu-python',a.gpu_python]
            metrics['triposr']=call(cmd,600)
            if json.loads((ai/'report.json').read_text()).get('real_generation') is not True:raise ValueError("no fresh TripoSR output")
            candidates=sorted(ai.glob('*.glb'))
            if len(candidates)!=1:raise ValueError(f"expected one fresh TripoSR GLB, found {len(candidates)}")
            incoming=candidates[0]
            if a.rig_humanoid:
                if a.uv or a.repair:raise ValueError("choose either tested humanoid rigging or static topology/UV work")
                rig=root/'rig'
                rig_python=json.loads((a.runtime.resolve()/'runtime.json').read_text())['python']
                original_input=incoming
                metrics['humanoid_rig']=call([rig_python,str(HERE.parent/'cloud-ai'/'rig_adaptive.py'),str(incoming),str(rig),'--texture','--mobile','--no-poses'],180)
                check=json.loads((rig/'report.json').read_text())
                required={'walk','attack','hurt','death'}
                if check.get('joints')!=26 or not required.issubset(check.get('clips',{})) or not all(check['clips'][k].get('accepted') is True for k in required):
                    raise ValueError("adaptive rig failed the 26-bone and deformation gate")
                incoming=rig/'robot_rig_candidate.glb'
                shutil.copy2(rig/'report.json',stage/'humanoid-rig.json')
            for name in ['report.json','manager.json']:shutil.copy2(ai/name,stage/('triposr-'+name))
        else:incoming=a.input.resolve()
        if original_input:shutil.copy2(original_input,stage/'triposr-unrigged.glb')
        src=stage/'source.glb'
        source_meta=glb(incoming);shutil.copy2(incoming,src)
        cmd=[blender,'--background','--factory-startup','--disable-autoexec','--threads',str(a.threads),
             '--python-exit-code','9','--python',str(HERE/'process.py'),'--',str(src),str(stage),'--render-device',a.render_device]
        for enabled,flag in [(a.repair,'--repair'),(a.uv,'--uv'),(a.views,'--views')]:
            if enabled:cmd.append(flag)
        if (a.command=='reconstruct' and not a.rig_humanoid) or getattr(a,'triposr_input_frame',False):
            cmd+=['--triposr-axis']
        if getattr(a,'motion_fbx',None):
            f=a.motion_fbx.resolve()
            with f.open('rb') as stream:
                if f.stat().st_size>LIMIT or stream.read(18)!=b'Kaydara FBX Binary':raise ValueError("expected a bounded binary FBX")
            cmd+=['--motion-fbx',str(f)]
        metrics['blender']=call(cmd,600)
        transfer=json.loads((stage/'blender.json').read_text()).get('fbx_motion')
        target=verify_exports(stage,source_meta,[x['clip'] for x in transfer['clips']] if transfer else ())
        (stage/'bridge.json').write_text(json.dumps({'source_type':kind,'blender_cli':version,'source':source_meta,
            'output_glb':target,'metrics':metrics,'format_limits':{'obj':'static geometry only'}},indent=2)+'\n')
        if out.exists():raise FileExistsError("output became occupied")
        stage.rename(out)
    print(out)

def parse(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for kind in ('reconstruct','process','parametric'):
        a=sub.add_parser(kind);a.add_argument('--output',type=Path,required=True)
        a.add_argument('--blender',default=os.environ.get('FORGE_BLENDER','blender'))
        a.add_argument('--threads',type=int,choices=range(1,5),default=4)
        a.add_argument('--views',action='store_true');a.add_argument('--render-device',choices=['auto','cpu'],default='auto')
        if kind!='parametric':
            a.add_argument('--repair',action='store_true');a.add_argument('--uv',action='store_true')
        if kind=='process':
            a.add_argument('--input',type=Path,required=True)
            a.add_argument('--motion-fbx',type=Path)
            a.add_argument('--triposr-input-frame',action='store_true',help='Explicitly reprocess a raw static TripoSR GLB in its native frame')
        elif kind=='parametric':a.add_argument('--recipe',required=True)
        else:
            a.add_argument('--runtime',type=Path,required=True);a.add_argument('--image',type=Path,required=True)
            a.add_argument('--device',choices=['auto','cpu','cuda'],default='auto');a.add_argument('--gpu-python')
            a.add_argument('--rig-humanoid',action='store_true',help='Optional experimental existing adaptive 26-bone rig; rejects unsupported shapes')
            a.add_argument('--resolution',type=int,choices=[128,192],default=128)
    return p.parse_args(argv)

if __name__=='__main__':
    try:run(parse())
    except (ValueError,OSError,subprocess.SubprocessError) as e:raise SystemExit(str(e)) from None
