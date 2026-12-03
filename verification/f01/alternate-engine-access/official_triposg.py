"""Public official demo, using two already-public Met CC0 artifacts exclusively."""
from pathlib import Path
from urllib.parse import urljoin,urlparse
import hashlib,json,sys,secrets,time
import requests

HOST="https://vast-ai-triposg.hf.space"
DEMO="VAST-AI/TripoSG"
DEMO_COMMIT="d51c5f2f4d5182f925a403b286d1e9faf519aaa2"

def call(s,session,api,data,wall=160):
    r=s.post(f"{HOST}/gradio_api/call/{api}",json={"data":data,"session_hash":session},timeout=15)
    r.raise_for_status()
    event=r.json()["event_id"]
    started=time.monotonic()
    with s.get(f"{HOST}/gradio_api/call/{api}/{event}",stream=True,timeout=(10,65)) as stream:
        stream.raise_for_status()
        event_name=""
        for line in stream.iter_lines(decode_unicode=True):
            if time.monotonic()-started>wall:raise TimeoutError("No demo completion in allowed wait")
            if line.startswith("event:"):event_name=line.split(":",1)[1].strip()
            if line.startswith("data:") and event_name in ("complete","error"):
                body=json.loads(line[5:])
                if event_name=="error":raise RuntimeError(f"Demo {api}: {str(body)[:700]}")
                return body
    raise RuntimeError("Demo stream closed without result")

def one(d,p,n,seed=0):
    f=p/n/"mask-rgba.png";metadata=json.loads((p/"source"/(n+".metadata.json")).read_text())
    if metadata["objectID"]!={"warrior":197033,"mercury":205648}[n] or not metadata["isPublicDomain"]:
        raise ValueError("Not the public Met input")
    r={"subject":n,"demo":DEMO,"demo_commit":DEMO_COMMIT,"input_rgba_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"parameters":{"seed":seed,"steps":50,"guidance":7.0,"simplify":True,"target_faces":60000}}
    started=time.monotonic()
    try:
        with requests.Session() as s:
            s.trust_env=True
            sess=secrets.token_hex(6)
            call(s,sess,"start_session",[],30)
            with f.open("rb") as data:
                response=s.post(f"{HOST}/gradio_api/upload",files={"files":(n+".png",data,"image/png")},timeout=20)
            response.raise_for_status()
            remote=response.json()[0]
            body=call(s,sess,"image_to_3d",[{"path":remote,"meta":{"_type":"gradio.FileData"}},seed,50,7.0,True,60000])
            file=body[0]
            link=urljoin(HOST,file["url"])
            if urlparse(link).netloc!=urlparse(HOST).netloc:raise ValueError("Unexpected output host")
            rr=s.get(link,timeout=30);rr.raise_for_status();bl=rr.content
            if len(bl)>24*1024**2 or bl[:4]!=b"glTF" or int.from_bytes(bl[8:12],"little")!=len(bl):raise ValueError("Not a bounded GLB response")
            (d/(n+"-TripoSG.glb")).write_bytes(bl)
            r.update(status="real_glb",sha256=hashlib.sha256(bl).hexdigest(),bytes=len(bl))
    except (ValueError,KeyError,RuntimeError,TimeoutError,requests.RequestException) as e:
        # Do not print the session, signed or temporary file paths.
        message=str(e).split(" for url:")[0][:700]
        r.update(status="not_generated",error=message)
    r["seconds"]=round(time.monotonic()-started,2)
    print(json.dumps(r),flush=True)
    return r

if __name__=="__main__":
    d,p=map(Path,sys.argv[1:]);out=[]
    for n in ("warrior","mercury"):
        res=one(d,p,n);out.append(res);(d/"TripoSG-results.json").write_text(json.dumps(out,indent=2)+"\n")
        if res["status"]!="real_glb":
            # One failed public request is enough to identify a gate; no retries
            # with alternate identities, endpoints or quotas.
            break
