"""One isolated candidate: upstream flow, BF16 CPU weights and F32 geometry coordinates."""
import argparse, ctypes, gc, json, os, resource, sys, threading, time
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("upstream",type=Path);p.add_argument("weights",type=Path);p.add_argument("image",type=Path);p.add_argument("glb",type=Path)
    p.add_argument("--steps",type=int,default=12)
    a=p.parse_args()
    if not 8<=a.steps<=20 or a.glb.exists():p.error("8–20 pilot steps, new output only")
    started=time.monotonic()
    def raw_rss():
        with open("/proc/self/status") as f:
            return next(int(x.split()[1]) for x in f if x.startswith("VmRSS:"))/1024
    def mark(k, **extra):
        print(json.dumps({"event":k,"seconds":round(time.monotonic()-started,2),"rss_mib":round(raw_rss(),1),**extra}),flush=True)
    def watchdog():
        while True:
            time.sleep(.5)
            available = next(int(s.split()[1]) for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))/1024
            if raw_rss() > 7100 or available < 1050:
                mark("memory_stop",available=available);os._exit(76)
    threading.Thread(target=watchdog,daemon=True).start()
    from triposg_cpu import install_cpu_shims, hierarchical_extract_cpu, rgba_to_engine_input, EXTRACT_STATS
    install_cpu_shims()
    sys.path.insert(0,str(a.upstream.resolve()))
    import torch,trimesh
    from safetensors.torch import save_file
    from triposg.pipelines import pipeline_triposg as pt
    from triposg.pipelines.pipeline_triposg import TripoSGPipeline
    torch.set_num_threads(min(8,len(os.sched_getaffinity(0))));torch.set_num_interop_threads(1)
    torch.manual_seed(42)
    mark("load_start")
    pipe=TripoSGPipeline.from_pretrained(str(a.weights.resolve()),torch_dtype=torch.bfloat16,use_safetensors=True,local_files_only=True,low_cpu_mem_usage=True)
    for tag in ("transformer","image_encoder_dinov2","vae"):
        values=list(getattr(pipe,tag).parameters())
        assert all(x.dtype==torch.bfloat16 and x.device.type=="cpu" for x in values), tag
        mark("model_loaded",model=tag,params=sum(x.numel() for x in values))
    del values
    encode=pipe.encode_image
    def encode_bf16(*args):
        mark("image_encoder_start")
        with torch.autocast("cpu",dtype=torch.bfloat16,cache_enabled=False): encoded=encode(*args)
        mark("image_encoder_done")
        return tuple(x.float() for x in encoded)
    # The scheduler and guidance combine float32 predictions. Autocast is limited to flow compute.
    def wrap_forward(forward):
        def predict(*args,**kwargs):
            with torch.autocast("cpu",dtype=torch.bfloat16,cache_enabled=False): z=forward(*args,**kwargs)
            return tuple(x.float() if torch.is_tensor(x) else x for x in z)
        return predict
    pipe.encode_image=encode_bf16
    pipe.transformer.forward=wrap_forward(pipe.transformer.forward)
    def progress(p,i,t,kw):
        mark("flow_step",step=i+1,total=a.steps)
        if i+1==a.steps:save_file({"latent":kw["latents"].detach().float().contiguous()},str(a.glb.with_suffix(".latents.safetensors")))
        return kw
    def decode(*args,**kw):
        mark("decode_setup")
        pipe.transformer=None
        pipe.image_encoder_dinov2=None
        gc.collect()
        ctypes.CDLL(None).malloc_trim(0)
        pipe.vae.float()
        original=pipe.vae.decode
        # The upstream default 50k simultaneously queried positions is costly on CPU.
        def chunked(z,*items,**k):
            return original(z,*items,num_chunks=8192,**k)
        pipe.vae.decode=chunked
        mark("decode_start")
        return hierarchical_extract_cpu(*args,**kw)
    pt.hierarchical_extract_geometry=decode
    # Retain the frozen rembg input, with stock foreground already centered.
    image=rgba_to_engine_input(a.image)
    image.save(a.glb.with_suffix(".engine.png"))
    pipe.set_progress_bar_config(disable=True)
    with torch.inference_mode():
        v,f=pipe(image=image,generator=torch.Generator("cpu").manual_seed(42),num_inference_steps=a.steps,
                 guidance_scale=7.0,dense_octree_depth=6,hierarchical_octree_depth=8,use_flash_decoder=False,
                 callback_on_step_end=progress).samples[0]
    if v is None or len(v)==0 or len(f)==0:raise RuntimeError("empty neural result")
    mesh=trimesh.Trimesh(vertices=v,faces=f,process=False)
    tmp=a.glb.with_suffix(".part.glb");mesh.export(tmp);os.link(tmp,a.glb);tmp.unlink()
    mark("finished",vertices=len(mesh.vertices),triangles=len(mesh.faces),max_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),extraction=EXTRACT_STATS)

if __name__=="__main__":main()
