"""Optional tested U2NetP runtime adapters, CPU only. Local generated weights cache."""
import hashlib,json,subprocess,tempfile,importlib.metadata
from pathlib import Path
import numpy as np

VERSIONS={'mnn':{'MNN':'3.6.2'},'ncnn':{'ncnn':'1.0.20261020','pnnx':'20261020'}}
FILES={'mnn':('u2netp.mnn',),'ncnn':('u2netp.ncnn.param','u2netp.ncnn.bin')}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def prepare(original,engine):
    from portable_cutout import model_file,SHA
    import onnx
    original=model_file(original.resolve())
    versions={name:importlib.metadata.version(name) for name in VERSIONS[engine]}
    if versions!=VERSIONS[engine]:raise ValueError('untested runtime version')
    versions['onnx']=importlib.metadata.version('onnx')
    if versions['onnx']!='1.17.0':raise ValueError('untested converter version')
    root=original.parent/('u2netp-'+engine+'-v1')
    base={'source_sha256':SHA,'versions':versions}
    if root.exists():
        manifest=json.loads((root/'manifest.json').read_text())
        expected={**base,'files':{n:digest(root/n) for n in FILES[engine]}}
        if manifest!=expected:raise ValueError('converted model cache integrity mismatch; remove cache to rebuild')
    else:
        with tempfile.TemporaryDirectory(dir=original.parent) as tmp:
            work=Path(tmp)/'converted';work.mkdir()
            g=onnx.load(str(original))
            slim=Path(tmp)/'u2netp-first.onnx'
            onnx.utils.extract_model(str(original),str(slim),[g.graph.input[0].name],[g.graph.output[0].name])
            onnx.checker.check_model(str(slim))
            if engine=='mnn':
                subprocess.run(['mnnconvert','-f','ONNX','--modelFile',str(slim),'--MNNModel',str(work/'u2netp.mnn'),'--bizCode','Forge','--keepInputFormat=1'],check=True,timeout=120)
            else:
                subprocess.run(['pnnx',str(slim),'inputshape=[1,3,320,320]','fp16=0','ncnnparam='+str(work/'u2netp.ncnn.param'),'ncnnbin='+str(work/'u2netp.ncnn.bin')],cwd=tmp,check=True,timeout=180)
            manifest={**base,'files':{n:digest(work/n) for n in FILES[engine]}}
            (work/'manifest.json').write_text(json.dumps(manifest,indent=2))
            work.rename(root)
    g=onnx.load(str(original))
    name=g.graph.input[0].name;out=g.graph.output[0].name
    if engine=='mnn':
        import MNN
        inter=MNN.Interpreter(str(root/'u2netp.mnn'));s=inter.createSession({'backend':'CPU','thread':2,'precision':'high'})
        inp=inter.getSessionInput(s,name)
        def fn(x):
            t=MNN.Tensor(tuple(x.shape),MNN.Halide_Type_Float,x,MNN.Tensor_DimensionType_Caffe)
            inp.copyFrom(t);inter.runSession(s)
            y=inter.getSessionOutput(s,out)
            host=MNN.Tensor(tuple(y.getShape()),MNN.Halide_Type_Float,MNN.Tensor_DimensionType_Caffe)
            y.copyToHostTensor(host)
            return np.asarray(host.getData(),dtype=np.float32).reshape(host.getShape()).copy()
    else:
        import ncnn
        net=ncnn.Net();net.opt.num_threads=2;net.opt.use_vulkan_compute=False;net.opt.use_fp16_storage=False;net.opt.use_fp16_arithmetic=False;net.opt.use_fp16_packed=False
        if net.load_param(str(root/'u2netp.ncnn.param'))!=0 or net.load_model(str(root/'u2netp.ncnn.bin'))!=0:raise ValueError('ncnn load failed')
        def fn(x):
            ex=net.create_extractor()
            if ex.input('in0',ncnn.Mat(x[0]).clone())!=0:raise ValueError('ncnn input failed')
            ret,y=ex.extract('out0')
            if ret!=0:raise ValueError('ncnn output failed')
            return np.array(y,copy=True)
    return fn,sum((root/n).stat().st_size for n in FILES[engine])
