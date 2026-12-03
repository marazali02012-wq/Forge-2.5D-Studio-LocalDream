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

