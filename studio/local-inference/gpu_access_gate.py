"""Read-only GPU hardware probe; software Vulkan/OpenCL is not mobile GPU proof."""
import argparse,ctypes as C,ctypes.util,json,os,platform,shutil,subprocess
from pathlib import Path

def opencl():
    name=ctypes.util.find_library('OpenCL')
    if not name:return {'available':False,'reason':'OpenCL loader missing','gpu_devices':[]}
    try:
        cl=C.CDLL(name);u=C.c_uint;ptr=C.c_void_p
        cl.clGetPlatformIDs.argtypes=[u,C.POINTER(ptr),C.POINTER(u)]
        cl.clGetDeviceIDs.argtypes=[ptr,C.c_ulonglong,u,C.POINTER(ptr),C.POINTER(u)]
        cl.clGetDeviceInfo.argtypes=[ptr,u,C.c_size_t,ptr,C.POINTER(C.c_size_t)]
        n=u();rc=cl.clGetPlatformIDs(0,None,C.byref(n))
        if rc or not n.value:return {'available':False,'reason':'no OpenCL platforms','status':rc,'gpu_devices':[]}
        if n.value>64:raise ValueError('unexpected platform count')
        pp=(ptr*n.value)();cl.clGetPlatformIDs(n,pp,None)
        devices=[]
        def info(dev,key):
            size=C.c_size_t()
            if cl.clGetDeviceInfo(dev,key,0,None,C.byref(size)) or not 0<size.value<16384:return ''
            buf=C.create_string_buffer(size.value)
            if cl.clGetDeviceInfo(dev,key,size,buf,None):return ''
            return buf.value.decode(errors='replace')
        for p in pp:
            count=u();status=cl.clGetDeviceIDs(p,4,0,None,C.byref(count)) # CL_DEVICE_TYPE_GPU
            if status or not count.value:continue
            if count.value>64:raise ValueError('unexpected device count')
            ids=(ptr*count.value)();cl.clGetDeviceIDs(p,4,count,ids,None)
            for dev in ids:
                name=info(dev,0x102b);vendor=info(dev,0x102c);version=info(dev,0x102f)
                software=any(x in (name+' '+vendor+' '+version).lower() for x in ('llvmpipe','lavapipe','pocl','swiftshader','software'))
                devices.append({'name':name,'vendor':vendor,'version':version,'software':software})
        return {'available':any(not d['software'] and d['name'] for d in devices),'gpu_devices':devices}
    except (OSError,ValueError,AttributeError) as e:return {'available':False,'reason':str(e),'gpu_devices':[]}

def vulkan():
    if not shutil.which('vulkaninfo'):return {'available':False,'reason':'vulkaninfo missing','devices':[]}
    p=subprocess.run(['vulkaninfo','--summary'],capture_output=True,text=True,timeout=30)
    devices=[];dev={}
    for line in p.stdout.splitlines():
        line=line.strip()
        if line.startswith('GPU') and line.endswith(':'):
            if dev:devices.append(dev)
            dev={}
        elif '=' in line:
            k,v=map(str.strip,line.split('=',1))
            if k in ('deviceType','deviceName','driverName','driverInfo'):dev[k]=v
    if dev:devices.append(dev)
    for d in devices:
        s=' '.join(d.values()).lower()
        d['software']=any(x in s for x in ('llvmpipe','lavapipe','swiftshader','software','physical_device_type_cpu'))
    valid=any(d.get('deviceType') in ('PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU','PHYSICAL_DEVICE_TYPE_DISCRETE_GPU') and not d['software'] for d in devices)
    return {'available':valid and p.returncode==0,'status':p.returncode,'devices':devices,'stderr':p.stderr[-2000:]}

def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args()
    report={'architecture':platform.machine(),'render_nodes':[str(p) for p in Path('/dev/dri').glob('renderD*')],'nvidia_nodes':[str(p) for p in Path('/dev').glob('nvidia*')],'opencl':opencl(),'vulkan':vulkan(),'inference_tested':False,'physical_android':False}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
