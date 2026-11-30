"""Read-only official GPU demo/API discovery. No uploads, GPU allocations, secrets or retry loops."""
import argparse,datetime,json,urllib.request,urllib.error
from pathlib import Path
SPACES={
 "triposr":("stabilityai/TripoSR","https://stabilityai-triposr.hf.space"),
 "triposg":("VAST-AI/TripoSG","https://vast-ai-triposg.hf.space"),
 "sf3d":("stabilityai/stable-fast-3d","https://stabilityai-stable-fast-3d.hf.space"),
 "hunyuan":("tencent/Hunyuan3D-2.1","https://tencent-hunyuan3d-2-1.hf.space"),
 "trellis2":("microsoft/TRELLIS.2","https://microsoft-trellis-2.hf.space")
}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def get(url):
    try:
        request=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"Forge-F01-readonly-probe/1.0"})
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=15) as f:
            raw=f.read(2_000_001)
            if len(raw)>2_000_000:return {"status":f.status,"error":"oversize"}
            try:return {"status":f.status,"data":json.loads(raw)}
            except ValueError:return {"status":f.status,"error":"not JSON"}
    except urllib.error.HTTPError as e:return {"status":e.code,"error":"HTTP"}
    except Exception as e:return {"status":None,"error":type(e).__name__}
def inspect(name,space,host):
    meta=get("https://huggingface.co/api/spaces/"+space)
    data=meta.get("data",{});data=data if isinstance(data,dict) else {}
    runtime=data.get("runtime") or {};runtime=runtime if isinstance(runtime,dict) else {}
    stage=runtime.get("stage");hardware=runtime.get("hardware")
    # A demo reporting ready is not proof of account access or GPU execution.
    api=get(host+"/gradio_api/info")
    info=api.get("data",{});endpoints=info.get("named_endpoints",{}) if isinstance(info,dict) else {}
    if not isinstance(endpoints,dict):endpoints={}
    return {"name":name,"space":space,"metadata_http":meta.get("status"),"metadata_error":meta.get("error"),"stage":stage,"hardware":hardware,"api_http":api.get("status"),"api_error":api.get("error"),"named_endpoints":[str(x)[:100] for x in endpoints if isinstance(x,str)][:50],"gpu_inference_verified":False,"user_image_uploaded":False,"production_enabled":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);a=p.parse_args()
    rows=[inspect(k,*v) for k,v in SPACES.items()]
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps({"checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"providers":rows,"read_only":True},indent=2))
    print(json.dumps(rows,indent=2))
if __name__=="__main__":main()
