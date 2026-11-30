"""Real U2NetP inference benchmark for ARM CPU and optional XNNPACK.
Require actual profiled XNNPACK execution, not silent CPU fallback.
No production integration from availability alone.
"""
import argparse, collections, json, platform, resource, statistics, time
from pathlib import Path
import numpy as np
from PIL import Image
import onnxruntime as ort
from portable_cutout import model_file, predict, compose

def main(root,weights,mode):
    root=root.resolve()
    weights=model_file(weights)
    available=ort.get_available_providers()
    meta={'machine':platform.machine(),'ort':ort.__version__,'available':available,'mode':mode,'physical_android':False}
    (root/'environment.json').write_text(json.dumps(meta,indent=2))
    if mode=='arm' and platform.machine() not in ('aarch64','arm64'):raise ValueError('not actual ARM64')
    if mode=='xnnpack' and 'XnnpackExecutionProvider' not in available:raise ValueError('XNNPACK unavailable; no successful fallback claim')
    configs={'cpu2':('CPUExecutionProvider',2),'cpu1':('CPUExecutionProvider',1)} if mode=='arm' else {'cpu2':('CPUExecutionProvider',2),'xnn2':('XnnpackExecutionProvider',2)}
    sessions={}
    for name,(ep,threads) in configs.items():
        o=ort.SessionOptions();o.inter_op_num_threads=1;o.intra_op_num_threads=threads if ep=='CPUExecutionProvider' else 1
        o.add_session_config_entry('session.intra_op.allow_spinning','0')
        o.enable_profiling=True;o.profile_file_prefix=str(root/name)
        providers=[ep] if ep=='CPUExecutionProvider' else [(ep,{'intra_op_num_threads':str(threads)}),'CPUExecutionProvider']
        start=time.perf_counter();s=ort.InferenceSession(str(weights),sess_options=o,providers=providers)
        if s.get_providers()[0]!=ep:raise ValueError('requested provider was not loaded')
        sessions[name]=(s,time.perf_counter()-start)
    report={}
    for obj in ('chair','flamingo'):
        for bg in ('gradient','pattern'):
            folder=root/'fixtures'/(obj+'-'+bg)
            im=Image.open(folder/'input.png').convert('RGB');truth=np.asarray(Image.open(folder/'truth.png').convert('L'))>=128
            result={};masks={}
            for name,(session,load) in sessions.items():
                predict(im,session)
                arr=[];secs=[]
                for _ in range(2):
                    start=time.perf_counter();a=predict(im,session);secs.append(time.perf_counter()-start)
                    arr.append(np.asarray(a).copy())
                if not np.array_equal(*arr):raise ValueError('repeat masks differ')
                masks[name]=arr[0];p=arr[0]>=128
                result[name]={'seconds':secs,'median_seconds':statistics.median(secs),'load_seconds':load,'truth_iou':float((p&truth).sum()/max(1,(p|truth).sum()))}
                rgba,_=compose(im,Image.fromarray(arr[0]));rgba.save(folder/(name+'.png'))
            ref=masks['cpu2'];sheet=Image.new('RGB',(im.width*4,im.height))
            sheet.paste(im,(0,0))
            refview=Image.new('RGB',im.size,(32,36,43));refview.paste(im,(0,0),Image.fromarray(truth.astype(np.uint8)*255));sheet.paste(refview,(im.width,0))
            for i,(name,a) in enumerate(masks.items(),2):
                p=ref>=128;q=a>=128
                result[name].update(mask_iou=float((p&q).sum()/max(1,(p|q).sum())),alpha_mae=float(np.abs(ref.astype(float)-a).mean()/255),time_reduction=1-result[name]['median_seconds']/result['cpu2']['median_seconds'])
                tile=Image.new('RGB',im.size,(32,36,43));tile.paste(im,(0,0),Image.fromarray(a));sheet.paste(tile,(i*im.width,0))
            sheet.save(folder/'views.png');report[folder.name]=result
    profiles={}
    for name,(s,_) in sessions.items():
        path=Path(s.end_profiling());events=json.loads(path.read_text());nodes=[e for e in events if e.get('cat')=='Node' and e.get('args',{}).get('provider')]
        counts=collections.Counter(e['args']['provider'] for e in nodes)
        durations=collections.Counter()
        for e in nodes:durations[e['args']['provider']]+=e.get('dur',0)
        profiles[name]={'calls':dict(counts),'duration_us':dict(durations)}
    result={**meta,'cases':report,'profiles':profiles,'peak_process_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024}
    (root/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
    if mode=='xnnpack' and not profiles['xnn2']['calls'].get('XnnpackExecutionProvider'):raise ValueError('no profiled XNNPACK node execution')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--weights',type=Path,required=True);p.add_argument('--mode',choices=['arm','xnnpack'],required=True);a=p.parse_args();main(a.root,a.weights,a.mode)
