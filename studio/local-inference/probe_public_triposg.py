"""One public TripoSG ZeroGPU smoke test sequence. Public fixtures only; no tokens, no retry or quota bypass.
An API response alone is not proof of real GPU execution. Never auto-enable production."""
import argparse,hashlib,json,time,uuid,urllib.parse
from pathlib import Path
import requests
from PIL import Image
HOST="https://vast-ai-triposg.hf.space"
FIXTURES=("chair","flamingo")
PIN="107cefdc244c39106fa830359024f6a2f1c78871"
MAX_BYTES=30_000_000

def read_json(response):
    response.raise_for_status()
    if len(response.content)>2_000_000:raise ValueError("oversize JSON")
    return response.json()

def get_bytes(s,url,limit):
    with s.get(url,timeout=(15,90),stream=True,allow_redirects=False) as res:
        if res.status_code!=200:raise RuntimeError("download HTTP "+str(res.status_code))
        out=bytearray()
        for chunk in res.iter_content(65536):
            out.extend(chunk)
            if len(out)>limit:raise ValueError("download exceeds limit")
        return bytes(out)

def call(s,endpoint,data,session):
    if endpoint not in ("start_session","image_to_3d"):raise ValueError("endpoint not allowed")
    x=read_json(s.post(HOST+"/gradio_api/call/"+endpoint,json={"data":data,"session_hash":session},timeout=25,allow_redirects=False))
    event=x.get("event_id","")
    if not isinstance(event,str) or not event or len(event)>128 or not all(c.isalnum() or c in "_-" for c in event):raise ValueError("bad event id")
    start=time.monotonic()
    with s.get(HOST+"/gradio_api/call/"+endpoint+"/"+event,stream=True,timeout=(15,115),allow_redirects=False) as resp:
        if resp.status_code!=200:raise RuntimeError("event HTTP "+str(resp.status_code))
        kind="";size=0
        for line in resp.iter_lines():
            size+=len(line)
            if size>2_000_000 or time.monotonic()-start>240:raise TimeoutError("event bound exceeded")
            if line.startswith(b"event:"):kind=line[6:].strip().decode("ascii",errors="replace")
            elif line.startswith(b"data:") and kind in ("complete","error"):
                value=json.loads(line[5:].strip())
                if kind=="error":raise RuntimeError("remote error: "+str(value)[:240])
                return value
    raise RuntimeError("no completion event")

def file_url(value):
    if not isinstance(value,list) or len(value)!=1 or not isinstance(value[0],dict):raise ValueError("unexpected output schema")
    f=value[0];url=f.get("url")
    if not isinstance(url,str):raise ValueError("no GLB URL returned")
    u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or u.hostname!="vast-ai-triposg.hf.space" or u.username or u.password or u.port not in (None,443) or not u.path.startswith(("/gradio_api/file=","/file=")):raise ValueError("untrusted GLB URL")
    return url

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    result={"provider":"VAST-AI/TripoSG","anonymous_only":True,"production_enabled":False,"cases":[],"status":"blocked"}
    s=requests.Session()
    # Prevent ambient credentials or user-configured proxy auth from being forwarded.
    s.trust_env=False
    try:
        info=read_json(s.get(HOST+"/gradio_api/info",timeout=20,allow_redirects=False))
        ep=info.get("named_endpoints",{}).get("/image_to_3d",{})
        names=[x.get("parameter_name") for x in ep.get("parameters",[])]
        result["api_parameters"]=names
        if names!=["image","seed","num_inference_steps","guidance_scale","simplify","target_face_num"]:raise ValueError("API contract changed; do not guess")
        session=uuid.uuid4().hex
        if "/start_session" in info.get("named_endpoints",{}):call(s,"start_session",[],session)
        for name in FIXTURES:
            case={"object":name,"status":"started"};result["cases"].append(case)
            folder=out/name;folder.mkdir(exist_ok=True)
            src=folder/"original.png"
            src.write_bytes(get_bytes(s,f"https://raw.githubusercontent.com/VAST-AI-Research/TripoSR/{PIN}/examples/{name}.png",10_000_000))
            im=Image.open(src).convert("RGBA")
            im.thumbnail((512,512),Image.Resampling.LANCZOS)
            bg=Image.new("RGB",im.size,"white");bg.paste(im,(0,0),im)
            inp=folder/"source.png";bg.save(inp)
            with inp.open("rb") as f:
                upload=read_json(s.post(HOST+"/gradio_api/upload",files={"files":("forge-public-"+name+".png",f,"image/png")},timeout=30,allow_redirects=False))
            if not isinstance(upload,list) or len(upload)!=1 or not isinstance(upload[0],str) or not upload[0].startswith("/tmp/") or len(upload[0])>1000:raise ValueError("invalid upload response")
            file={"path":upload[0],"meta":{"_type":"gradio.FileData"}}
            t=time.monotonic()
            # Minimum supported steps to limit shared GPU consumption; no quota retries.
            value=call(s,"image_to_3d",[file,42,8,7.0,True,30000],session)
            raw=get_bytes(s,file_url(value),MAX_BYTES)
            if len(raw)<20 or raw[:4]!=b"glTF" or int.from_bytes(raw[4:8],"little")!=2 or int.from_bytes(raw[8:12],"little")!=len(raw):raise ValueError("invalid GLB header")
            (folder/"model.glb").write_bytes(raw)
            import trimesh,numpy as np
            mesh=trimesh.load(folder/"model.glb",force="mesh",process=False)
            if not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or np.ptp(mesh.vertices,axis=0).min()<=0:raise ValueError("invalid 3D geometry")
            case.update(status="glb_received",seconds=time.monotonic()-t,triangles=len(mesh.faces),vertices=len(mesh.vertices),watertight=bool(mesh.is_watertight),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            (out/"report.json").write_text(json.dumps(result,indent=2))
        result["status"]="two_glb_received"
    except Exception as e:
        # Stop on any error or quota denial. No alternate account or repeat request.
        result["error_type"]=type(e).__name__
        # Requests exceptions can contain a returned temporary path; don't print arbitrary server response.
        if isinstance(e,(RuntimeError,ValueError,TimeoutError)):result["reason"]=str(e)[:300]
        if result["cases"] and result["cases"][-1]["status"]=="started":result["cases"][-1]["status"]="blocked"
    finally:
        s.close()
        (out/"report.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);a=p.parse_args();run(a.out)
