"""Run the existing Forge animated HTTP pipeline inside one private, CPU-only Kaggle session."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CLOUD = Path(__file__).resolve().parent
REVISION = "5b521936b01fbe1890f6f9baed0254ab6351c04a"
UPSTREAM = "107cefdc244c39106fa830359024f6a2f1c78871"
MAX_OUTPUT = 8_000_000


def run(args, **kwargs):
    subprocess.run([str(x) for x in args], check=True, **kwargs)


def bootstrap(job_id, source_hash, started, admitted=None):
    sources = [p for p in Path("/kaggle/input").rglob("*")
               if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".webp", ".png")]
    if len(sources) != 1 or hashlib.sha256(sources[0].read_bytes()).hexdigest() != source_hash:
        raise ValueError("Private input does not match the submitted image")
    if hashlib.sha256(("forge:animated:v1:" + source_hash).encode()).hexdigest() != job_id:
        raise ValueError("Animated job identity does not match the input")
    dest = Path("/kaggle/working/forge-f01-auto")
    dest.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="forge-character-") as tmp:
        work = Path(tmp)
        run([sys.executable, "-m", "pip", "install", "--quiet", "uv==0.9.26"])
        uv = [sys.executable, "-m", "uv"]
        run([*uv, "venv", "--python", "3.11", work/"venv"])
        python = work/"venv/bin/python"
        run([*uv, "pip", "install", "--python", python, "--index-url", "https://download.pytorch.org/whl/cpu",
             "torch==2.5.1", "torchvision==0.20.1"])
        run([*uv, "pip", "install", "--python", python, "-r", CLOUD/"space/requirements-cpu.txt"])
        tripo = work/"TripoSR"
        run(["git", "init", "-q", tripo])
        run(["git", "-C", tripo, "fetch", "-q", "--depth=1", "https://github.com/VAST-AI-Research/TripoSR.git", UPSTREAM])
        run(["git", "-C", tripo, "checkout", "-q", "--detach", "FETCH_HEAD"])
        shutil.copy2(CLOUD.parent/"torchmcubes.py", tripo/"torchmcubes.py")
        env = dict(os.environ, PYTHONPATH=str(tripo), OPENBLAS_NUM_THREADS="1", FORGE_CPU_THREADS="4")
        if not (shutil.which("node") and shutil.which("npm")):
            run([*uv, "pip", "install", "--python", python, "nodejs-wheel-binaries==22.12.0"])
            bindir = subprocess.check_output([python, "-c", "import nodejs_wheel,pathlib;print(pathlib.Path(nodejs_wheel.__file__).parent/'bin')"], text=True).strip()
            env["PATH"] = bindir + ":" + env["PATH"]
        run(["npm", "install", "--no-save", "--ignore-scripts", "gltf-validator@2.0.0-dev.3.10"], cwd=work, env=env)
        shutil.copy2(CLOUD.parents[1]/"verification/f01/khronos_check.mjs", work/"khronos_check.mjs")
        args = [python, __file__, "produce", job_id, source_hash, started, sources[0], dest, work]
        if admitted is not None:
            args.append(admitted)
        run(args, env=env)


def produce(job_id, source_hash, started, source, dest, work, admitted=None):
    from PIL import Image
    source, dest, work = map(Path, (source, dest, work))
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source_hash or len(raw) > 5*1024*1024:
        raise ValueError("Wrong input")
    with Image.open(source) as image:
        content_type = {"PNG":"image/png", "JPEG":"image/jpeg", "WEBP":"image/webp"}[image.format]
    token = secrets.token_hex(32)
    with socket.socket() as port_socket:
        port_socket.bind(("127.0.0.1",0))
        port = str(port_socket.getsockname()[1])
    origin = "http://127.0.0.1:" + port
    env = dict(os.environ, FORGE_BIND="127.0.0.1", PORT=port, FORGE_API_TOKEN=token)
    server = subprocess.Popen([sys.executable, str(CLOUD/"private_api.py")], env=env)
    try:
        for attempt in range(60):
            if server.poll() is not None:
                raise RuntimeError("Inference service exited")
            try:
                with urlopen(origin+"/health", timeout=2) as ping:
                    if ping.status == 200:
                        break
            except URLError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Local inference service unavailable")
        req = Request(origin+"/v1/generate-rig", data=raw, headers={"Authorization":"Bearer "+token, "Content-Type":content_type})
        request_time = time.time()
        start = time.monotonic()
        try:
            with urlopen(req, timeout=440) as response:
                if response.headers.get_content_type() != "model/gltf-binary":
                    raise ValueError("Wrong model type")
                timings = response.headers.get("Server-Timing","")
                data = response.read(MAX_OUTPUT+1)
        except HTTPError as exc:
            if exc.code != 422 or "mesh;dur=" not in (exc.headers.get("Server-Timing") or ""):
                raise
            timings = exc.headers.get("Server-Timing","")
            data = None
        generation = time.monotonic()-start
    finally:
        server.terminate()
        try:
            server.wait(6)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    gate = {"gate_passed":False}
    if data is not None and len(data) <= MAX_OUTPUT:
        if struct.unpack_from("<4sII",data) != (b"glTF",2,len(data)):
            raise ValueError("Corrupt GLB")
        doc = json.loads(data[20:20+struct.unpack_from("<I",data,12)[0]])
        p = doc["meshes"][0]["primitives"][0]
        attrs = p["attributes"]
        names = sorted(a["name"] for a in doc["animations"])
        joints = len(doc["skins"][0]["joints"])
        if joints != 26 or names != ["attack","death","hurt","idle","walk"] or not {"TEXCOORD_0","JOINTS_0","WEIGHTS_0"} <= attrs.keys():
            raise ValueError("Incomplete animated character")
        tex = doc["materials"][p["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        if "bufferView" not in doc["images"][doc["textures"][tex]["source"]]:
            raise ValueError("External texture")
        candidate = work/"character.glb"
        candidate.write_bytes(data)
        checked = json.loads(subprocess.check_output(["node",str(work/"khronos_check.mjs"),str(candidate)], text=True))
        if (checked["errors"],checked["warnings"]) != (0,0):
            raise ValueError("Invalid animated GLB")
        if not (0 < checked["vertices"] <= 30_000 and 0 < checked["triangles"] <= 60_000):
            raise ValueError("Mobile geometry budget exceeded")
        shutil.copyfile(candidate,dest/"mobile.glb")
        gate.update(gate_passed=True, profile="animated", joints=joints, clips=names,
                    triangles=checked["triangles"],vertices=checked["vertices"],khronos=checked,
                    glb_sha256=hashlib.sha256(data).hexdigest(),glb_bytes=len(data))
    stages = {name: round(float(ms)/1000,3) for name,ms in re.findall(r"(mesh|load|inference|rig);dur=([0-9.]+)",timings)}
    stages.update(setup=round(request_time-float(started),3), validation=round(time.monotonic()-start-generation,3))
    if admitted is not None:
        stages.update(wait=round(float(started)-float(admitted),3), total_to_kernel_output=round(time.time()-float(admitted),3))
    report = {"timings":stages,"job_id":job_id,"original_sha256":source_hash,"engine":"TripoSR","model_revision":REVISION,
              "actual_inference":True,"mobile":gate,"generation_seconds":round(generation,3),
              "session_seconds":round(time.time()-float(started),3),"hardware":"cpu"}
    (dest/"report.json").write_text(json.dumps(report,indent=2))
    print("Animated model accepted:",gate["gate_passed"],flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "produce":
        produce(*sys.argv[2:])
    elif sys.argv[1] == "bootstrap":
        bootstrap(*sys.argv[2:])
    else:
        raise SystemExit("Expected bootstrap or produce")
