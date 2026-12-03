"""Private single-worker image-to-GLB API. Requires adequate CPU RAM."""
import atexit,time,hashlib
from inference_worker import InferenceWorker
import hmac,io,os,pathlib,subprocess,sys,tempfile,threading,struct,json
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from PIL import Image,ImageOps
ROOT=pathlib.Path(__file__).resolve().parent
TOKEN=os.environ.get("FORGE_API_TOKEN","")
if len(TOKEN)<32:raise RuntimeError("Set a strong FORGE_API_TOKEN")
ORIGINS=set(os.environ.get("FORGE_ALLOWED_ORIGINS","").split(","))-{""}
LOCK=threading.Lock()
MESH_WORKER=InferenceWorker()
atexit.register(MESH_WORKER.close)
REQUIRED_CLIPS={"idle","walk","attack","hurt","death"}
LIMIT=5*1024*1024
Image.MAX_IMAGE_PIXELS=12_000_000
class BoundedServer(ThreadingHTTPServer):
    slots=threading.BoundedSemaphore(8)
    def process_request(self,request,client_address):
        request.settimeout(20)
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request);return
        try:super().process_request(request,client_address)
        except Exception:
            self.slots.release();raise
    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self.slots.release()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def cors(self):
        origin=self.headers.get("Origin")
        if origin in ORIGINS:
            self.send_header("Access-Control-Allow-Origin",origin);self.send_header("Vary","Origin")
    def respond(self,status,body,typ="application/json"):
        if isinstance(body,dict):body=json.dumps(body).encode()
        self.send_response(status);self.cors()
        if typ == "model/gltf-binary":
            self.send_header("X-Forge-GLB-SHA256",hashlib.sha256(body).hexdigest())
        if getattr(self, "timings", None):
            self.send_header("Server-Timing", ", ".join(self.timings))
            self.send_header("Access-Control-Expose-Headers", "Server-Timing, X-Forge-GLB-SHA256")
        self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers()
        try:self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_OPTIONS(self):
        if self.headers.get("Origin") not in ORIGINS:self.respond(403,{"error":"origin not permitted"});return
        self.send_response(204);self.cors();self.send_header("Access-Control-Allow-Methods","POST, GET, OPTIONS");self.send_header("Access-Control-Allow-Headers","Authorization, Content-Type");self.send_header("Content-Length","0");self.end_headers()
    def do_GET(self):
        if self.path=="/health":self.respond(200,{"service":"forge-triposr-cpu","version":"R70.34","busy":LOCK.locked()})
        else:self.respond(404,{"error":"not found"})
    def do_POST(self):
        self.timings = []
        self.connection.settimeout(20)
        # Preserve the existing endpoint and rig behavior. Opt-in static
        # high-detail extraction uses the same real model and safety limits.
        if self.path in ("/v1/generate","/v1/generate?resolution=128","/v1/generate-rig"):
            resolution="128"
        elif self.path=="/v1/generate?resolution=192":
            resolution="192"
        elif self.path.startswith("/v1/generate?"):
            self.respond(400,{"error":"resolution must be 128 or 192"});return
        else:
            self.respond(404,{"error":"not found"});return
        if self.headers.get("Origin") and self.headers.get("Origin") not in ORIGINS:self.respond(403,{"error":"origin not permitted"});return
        if not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+TOKEN):self.respond(401,{"error":"unauthorized"});return
        if self.headers.get("Content-Type","").split(";")[0] not in ("image/png","image/jpeg","image/webp"):self.respond(415,{"error":"PNG/JPEG/WebP required"});return
        try:n=int(self.headers.get("Content-Length","0"))
        except ValueError:n=0
        if not 0<n<=LIMIT:self.respond(413,{"error":"image exceeds 5 MB or invalid length"});return
        if not LOCK.acquire(blocking=False):self.respond(429,{"error":"one generation at a time"});return
        try:
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("incomplete upload")
            with tempfile.TemporaryDirectory(prefix="forge-ai-") as td:
                path=pathlib.Path(td)
                with Image.open(io.BytesIO(raw)) as src:
                    if src.format not in ("PNG","JPEG","WEBP") or src.width*src.height>12_000_000:raise ValueError("invalid image")
                    im=ImageOps.exif_transpose(src).convert("RGBA");im.thumbnail((768,768))
                    if im.getchannel("A").getextrema()==(0,0):raise ValueError("empty transparent image")
                    im.save(path/"input.png")
                env=dict(os.environ,FORGE_IMAGE=str(path/"input.png"),FORGE_OUTPUT=str(path/"result"),FORGE_RESOLUTION=resolution)
                env.pop("FORGE_API_TOKEN",None)
                env["FORGE_RELAX"]="1" if self.path.endswith("-rig") else "0"
                started = time.monotonic()
                stats = MESH_WORKER.generate(path/"result", path/"input.png", int(resolution), self.path.endswith("-rig"))
                self.timings = [f'mesh;dur={(time.monotonic()-started)*1000:.1f}',
                                f'inference;dur={stats["inference_seconds"]*1000:.1f}',
                                f'load;dur={stats["load_seconds"]*1000:.1f}',
                                'model-cache;desc="' + ('hit' if stats["model_reused"] else 'miss') + '"']
                if self.path=="/v1/generate-rig":
                    mesh=path/"result/relaxed.glb"
                    if not mesh.exists():mesh=path/"result/generated.glb"
                    rig_started = time.monotonic()
                    proc=subprocess.run([sys.executable,str(ROOT/"rig_adaptive.py"),str(mesh),str(path/"rig"),"--texture","--no-poses","--mobile"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=100)
                    self.timings.append(f"rig;dur={(time.monotonic()-rig_started)*1000:.1f}")
                    if proc.returncode:
                        self.respond(422,{"error":"Bu model için iskelet oluşturulamadı. Statik üretimi kullanabilirsin."});return
                    rig=path/"rig"
                    metrics=json.loads((rig/"report.json").read_text())
                    if (metrics.get("joints") != 26 or set(metrics.get("clips", {})) != REQUIRED_CLIPS
                            or not all(c.get("accepted") is True for c in metrics["clips"].values())):
                        self.respond(422,{"error":"Animasyon deformasyon sınırını geçti."});return
                    output=rig/"robot_rig_candidate.glb"
                    if output.stat().st_size>8_000_000:
                        self.respond(422,{"error":"Animasyonlu model telefon bütçesini aştı."});return
                    self.respond(200,output.read_bytes(),"model/gltf-binary");return
                source=path/"result/generated.glb"
                def fits_editor(data):
                    if len(data)<28 or struct.unpack_from("<4sII",data)!=(b"glTF",2,len(data)):raise RuntimeError("invalid model")
                    jl=struct.unpack_from("<I",data,12)[0];g=json.loads(data[20:20+jl]);p=g["meshes"][0]["primitives"][0]
                    return len(data)<=8_000_000 and g["accessors"][p["attributes"]["POSITION"]]["count"]<=30000 and g["accessors"][p["indices"]]["count"]<=180000
                data=source.read_bytes()
                if not fits_editor(data) and os.getenv("FORGE_STATIC_LOD")=="1":
                    # Explicit experimental opt-in; never reduce a model that already fits.
                    # Keep original untouched, reject if no safe candidate exists.
                    lod=path/"lod"
                    try:
                        proc=subprocess.run([sys.executable,str(ROOT/"lod_qa.py"),str(source),str(lod),"--fit-editor"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
                        if proc.returncode==0:
                            selected=json.loads((lod/"report.json").read_text())["selected"]
                            if selected and selected["accepted"] and selected["name"] in ("component_quadric_58k","component_quadric_40k","component_quadric_20k"):
                                candidate=(lod/(selected["name"]+".glb")).read_bytes()
                                if fits_editor(candidate):data=candidate
                    except (OSError,ValueError,KeyError,RuntimeError,subprocess.TimeoutExpired):pass
                if not fits_editor(data):
                    self.respond(422,{"error":"Model düzenleyici sınırını aştı. Standart çözünürlük (128) ile yeniden deneyin."});return
                self.respond(200,data,"model/gltf-binary")
        except (subprocess.TimeoutExpired,TimeoutError):self.respond(504,{"error":"generation timed out"})
        except (ValueError,OSError,Image.DecompressionBombError):self.respond(400,{"error":"invalid image or upload"})
        except Exception:self.respond(500,{"error":"generation failed"})
        finally:LOCK.release()
if __name__=="__main__":BoundedServer((os.getenv("FORGE_BIND","127.0.0.1"),int(os.getenv("PORT","8765"))),Handler).serve_forever()
