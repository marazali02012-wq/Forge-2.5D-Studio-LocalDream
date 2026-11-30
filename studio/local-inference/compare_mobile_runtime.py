"""Evaluate real portable U2NetP ONNX against MNN or ncnn; CPU x64 only.
Two objects, two backgrounds, two measured runs per case, no automatic adoption.
"""
import argparse,json,subprocess,time,statistics
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import onnx
import onnxruntime as ort
from portable_cutout import model_file

def prep(im):
    x=np.asarray(im.resize((320,320),Image.Resampling.LANCZOS),dtype=np.float32)
    x/=max(float(x.max()),1)
    x=(x-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
    return np.ascontiguousarray(x.transpose(2,0,1)[None])

def alpha(y,size):
    y=np.asarray(y,dtype=np.float32).squeeze()
    if y.shape!=(320,320) or not np.isfinite(y).all() or float(np.ptp(y))<1e-8:raise ValueError('invalid inference output')
    y=(y-y.min())/np.ptp(y)
    return np.asarray(Image.fromarray(np.rint(y*255).astype(np.uint8)).resize(size,Image.Resampling.LANCZOS))

def convert(original,root,engine):
    g=onnx.load(str(original))
    name=g.graph.input[0].name;out=g.graph.output[0].name
    # Only first side-output is used by the existing Forge model.
    slim=root/'u2netp-first.onnx'
    onnx.utils.extract_model(str(original),str(slim),[name],[out])
    onnx.checker.check_model(str(slim))
    if engine=='mnn':
        converted=root/'u2netp.mnn'
        subprocess.run(['mnnconvert','-f','ONNX','--modelFile',str(slim),'--MNNModel',str(converted),'--bizCode','Forge','--keepInputFormat=1'],check=True,timeout=120)
        import MNN
        inter=MNN.Interpreter(str(converted));s=inter.createSession({'backend':'CPU','thread':2,'precision':'high'})
        inp=inter.getSessionInput(s,name)
        def fn(x):
            t=MNN.Tensor(tuple(x.shape),MNN.Halide_Type_Float,x,MNN.Tensor_DimensionType_Caffe)
            inp.copyFrom(t);inter.runSession(s)
            y=inter.getSessionOutput(s,out)
            host=MNN.Tensor(tuple(y.getShape()),MNN.Halide_Type_Float,MNN.Tensor_DimensionType_Caffe)
            y.copyToHostTensor(host)
            return np.asarray(host.getData(),dtype=np.float32).reshape(host.getShape()).copy()
        return fn,converted.stat().st_size
    param=root/'u2netp.ncnn.param';weights=root/'u2netp.ncnn.bin'
    subprocess.run(['pnnx',str(slim),'inputshape=[1,3,320,320]','fp16=0','ncnnparam='+str(param),'ncnnbin='+str(weights)],cwd=root,check=True,timeout=180)
    import ncnn
    net=ncnn.Net();net.opt.num_threads=2;net.opt.use_vulkan_compute=False;net.opt.use_fp16_storage=False;net.opt.use_fp16_arithmetic=False;net.opt.use_fp16_packed=False
    if net.load_param(str(param))!=0 or net.load_model(str(weights))!=0:raise ValueError('ncnn model load failed')
    def fn(x):
        ex=net.create_extractor()
        if ex.input('in0',ncnn.Mat(x[0]).clone())!=0:raise ValueError('ncnn input failed')
        ret,y=ex.extract('out0')
        if ret!=0:raise ValueError('ncnn output failed')
        return np.array(y,copy=True)
    return fn,param.stat().st_size+weights.stat().st_size

def main(root,engine):
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    model=model_file(root/'u2netp.onnx')
    opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1
    orts=ort.InferenceSession(str(model),sess_options=opt,providers=['CPUExecutionProvider'])
    name=orts.get_inputs()[0].name;out=orts.get_outputs()[0].name
    baseline=lambda x:orts.run([out],{name:x})[0]
    fn,size=convert(model,root,engine)
    report={}
    for obj in ('chair','flamingo'):
        for bg in ('gradient','pattern'):
            d=root/'fixtures'/(obj+'-'+bg);im=Image.open(d/'input.png').convert('RGB');x=prep(im);truth=np.asarray(Image.open(d/'truth.png').convert('L'))>=128
            baseline(x);fn(x)
            masks={};times={}
            for label,predict in [('ort',baseline),(engine,fn)]:
                times[label]=[];arr=[]
                for _ in range(2):
                    t=time.perf_counter();y=predict(x);times[label].append(time.perf_counter()-t);arr.append(alpha(y,im.size))
                masks[label]=arr[0]
                if not np.array_equal(*arr):raise ValueError('repeated masks differ')
                Image.fromarray(arr[0]).save(d/(label+'.png'))
            a=masks['ort'];c=masks[engine];p=a>=128;q=c>=128
            iou=lambda m:float((m&truth).sum()/max(1,(m|truth).sum()))
            report[d.name]={'seconds':times,'speedup':statistics.median(times['ort'])/statistics.median(times[engine]),'ort_iou':iou(p),'candidate_iou':iou(q),'mask_iou':float((p&q).sum()/max(1,(p|q).sum())),'alpha_mae':float(np.abs(a.astype(float)-c).mean()/255)}
            sheet=Image.new('RGB',(im.width*4,im.height))
            for i,mask in enumerate([np.full(a.shape,255,np.uint8),truth.astype(np.uint8)*255,a,c]):
                tile=Image.new('RGB',im.size,(32,36,43));tile.paste(im,(0,0),Image.fromarray(mask));sheet.paste(tile,(i*im.width,0))
            sheet.save(d/'runtime-views.png')
    result={'engine':engine,'converted_bytes':size,'cases':report,'physical_android':False,'quality_approved':False}
    (root/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('engine',choices=['mnn','ncnn']);a=p.parse_args();main(a.root,a.engine)
