"""Hard network isolation before third-party imports or image decoding."""
import ctypes as C
import errno,json,socket,sys,time
from pathlib import Path
def no_inet():
 lib=C.CDLL("libseccomp.so.2",use_errno=True)
 ctxfn=lib.seccomp_init;ctxfn.argtypes=[C.c_uint32];ctxfn.restype=C.c_void_p
 lib.seccomp_release.argtypes=[C.c_void_p]
 lib.seccomp_syscall_resolve_name.argtypes=[C.c_char_p];lib.seccomp_syscall_resolve_name.restype=C.c_int
 lib.seccomp_load.argtypes=[C.c_void_p];lib.seccomp_load.restype=C.c_int
 class Compare(C.Structure):
  _fields_=[("arg",C.c_uint),("op",C.c_int),("a",C.c_uint64),("b",C.c_uint64)]
 add=lib.seccomp_rule_add_array;add.argtypes=[C.c_void_p,C.c_uint32,C.c_int,C.c_uint,C.POINTER(Compare)];add.restype=C.c_int
 ctx=ctxfn(0x7fff0000)
 if not ctx: raise RuntimeError("Seccomp initialization failed")
 try:
  sysnr=lib.seccomp_syscall_resolve_name(b"socket")
  for family in (socket.AF_INET,socket.AF_INET6,socket.AF_PACKET):
   if sysnr<0 or add(ctx,0x00050000|errno.EPERM,sysnr,1,C.byref(Compare(0,4,family,0))): raise RuntimeError("Could not deny internet sockets")
  if lib.seccomp_load(ctx): raise RuntimeError("Could not activate network policy")
 finally: lib.seccomp_release(ctx)
 for family in (socket.AF_INET,socket.AF_INET6):
  try:
   with socket.socket(family): pass
  except PermissionError: continue
  raise RuntimeError("Internet socket isolation self-check failed")

rt,image,out,res,*args=sys.argv[1:]
device=args[0] if args else 'cpu'
no_inet()
start=time.monotonic()
sys.path[:0]=[rt,str(Path(rt)/"vendor")]
from PIL import Image
Image.MAX_IMAGE_PIXELS=20000000
with Image.open(image) as src:
 if src.format not in ("PNG","JPEG","WEBP") or src.width*src.height>20000000: raise ValueError("Expected PNG, JPEG or WebP up to 20 MP")
 src.verify()
from cpu_probe import generate
try:
 result=generate(out,image,int(res),False,device=device)
except Exception as exc:
 # A failed image decode, checksum or arbitrary engine crash must never look like a GPU fallback.
 if device.startswith('cuda:'):
  import torch
  message=str(exc).casefold()
  oom=isinstance(exc,torch.cuda.OutOfMemoryError) or message.startswith('cuda error: out of memory')
  unavailable=any(message.startswith(prefix) for prefix in (
   'cuda error: no cuda-capable device is detected','cuda error: device is busy or unavailable',
   'found no nvidia driver','no cuda gpus are available','cuda driver version is insufficient',
   'cuda error: all cuda-capable devices are busy or unavailable','cuda error: device has been lost'))
  if oom or unavailable:
   (Path(out)/'backend-failure.json').write_text(json.dumps({'device':device,'reason':'cuda_out_of_memory' if oom else 'cuda_unavailable'}))
 raise
if result.get("real_generation") is not True: raise RuntimeError("No real GLB was generated")
result.update(network_guard="Linux seccomp AF_INET/AF_INET6 self-check passed",engine="TripoSR",worker_wall_seconds=time.monotonic()-start)
(Path(out)/"report.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
