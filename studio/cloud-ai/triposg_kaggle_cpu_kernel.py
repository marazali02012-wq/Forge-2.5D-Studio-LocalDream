"""F01 private Kaggle CPU session: BiRefNet soft mask -> TripoSG on CPU.

No GPU, TPU or accelerator quota is requested, so the session does not wait in
the GPU queue. The Forge server prepends FORGE_JOB_ID, FORGE_IMAGE_SHA256 and
FORGE_FILES (the exact forge_mask.py, triposg_cpu.py and permissive mobile LOD
sources it ships). The session also builds the gated mobile GLB, so a thin proxy
only verifies and serves an <= 8 MB file.
Research evaluation only.
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys

assert pathlib.Path("/kaggle/working").is_dir(), "Use Kaggle"
base = pathlib.Path("/tmp/forge-f01-kaggle-cpu")
base.mkdir(exist_ok=True)
venv = base / "py310"
tripo_src = base / "TripoSG"
rev = "fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c"
tripo_rev = "2c1c516d22d58db486a058d98d31bb6177344e06"
sam2_rev = "2b90b9f5ceec907a1c18123530e92e794ad901a4"
sam2_sha = "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69"
env = dict(os.environ, HF_HUB_DISABLE_XET="1", PYTHONNOUSERSITE="1", SAM2_BUILD_CUDA="0")
env.pop("PYTHONPATH", None)


def run(args, cwd=None, timeout=3600):
    print("RUN:", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, env=env, check=True, timeout=timeout)


assert shutil.disk_usage(base).free > 14 * 2**30, "14 GiB free disk required"
# Live 2026-11-28: SAM2 refuses to import when the script's own directory
# contains the sam2 checkout, so Forge sources live in a separate folder.
forge = base / "forge"
forge.mkdir(exist_ok=True)
for name, source in FORGE_FILES.items():  # noqa: F821 - prepended by the server
    assert name in ("forge_color.py", "forge_image.py", "forge_mask.py", "forge_orient.py", "forge_texture.py", "triposg_cpu.py", "triposg_openmesh_lod.py", "triposg_permissive_lod.py",
                    "openmvs_mobile_lod.py", "khronos_check.mjs")
    if name.endswith(".py"):
        compile(source, name, "exec")
    (forge / name).write_text(source)
run([sys.executable, "-m", "pip", "install", "uv==0.9.26"])
run([sys.executable, "-m", "uv", "python", "install", "3.10"])
if not (venv / "bin/python").exists():
    run([sys.executable, "-m", "uv", "venv", "--python", "3.10", "--seed", venv])
py = venv / "bin/python"
run([py, "-m", "pip", "install", "torch==2.5.1", "torchvision==0.20.1",
     "--index-url", "https://download.pytorch.org/whl/cpu"])
run([py, "-m", "pip", "install", "numpy==1.26.4", "scipy==1.11.4", "diffusers==0.32.2",
     "transformers==4.49.0", "huggingface-hub==0.28.1", "safetensors==0.5.3", "accelerate==1.4.0",
     "peft==0.14.0", "einops==0.8.1", "opencv-python-headless==4.10.0.84", "trimesh==4.5.3",
     "omegaconf==2.3.0", "scikit-image==0.24.0", "jaxtyping==0.2.38", "typeguard==2.13.3",
     "pymeshlab==2022.2.post4", "Pillow==11.1.0", "timm==1.0.15", "kornia==0.8.0",
     "hydra-core==1.3.2", "iopath==0.1.10", "setuptools", "wheel"])
if not tripo_src.exists():
    run(["git", "clone", "https://github.com/VAST-AI-Research/TripoSG.git", tripo_src])
run(["git", "-C", tripo_src, "checkout", "--detach", rev])
sam2_src = base / "sam2"
if not sam2_src.exists():
    run(["git", "clone", "https://github.com/facebookresearch/sam2.git", sam2_src])
run(["git", "-C", sam2_src, "checkout", "--detach", sam2_rev])
run([py, "-m", "pip", "install", "--no-build-isolation", "--no-deps", "-e", sam2_src])
checkpoint = base / "sam2.1_hiera_tiny.pt"
run(["curl", "-fsSL", "-o", checkpoint,
     "https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt"])
assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == sam2_sha, "SAM2 checksum mismatch"
weights = base / "TripoSG-weights"
run([py, "-c", "from huggingface_hub import snapshot_download as s; s('VAST-AI/TripoSG', revision="
     + repr(tripo_rev) + ", allow_patterns=['*.json','*.safetensors','*.txt'], local_dir=" + repr(str(weights)) + ")"])

out = pathlib.Path("/kaggle/working/forge-f01-auto")
out.mkdir(exist_ok=False)
inputs = [p for p in pathlib.Path("/kaggle/input").rglob("*")
          if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
assert len(inputs) == 1, "Expected exactly one private image"
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()  # noqa: E731
assert sha(inputs[0]) == FORGE_IMAGE_SHA256, "Unexpected input bytes"  # noqa: F821
# F01.01 shared intake rules (forge_image.py), the same the Forge server applied.
run([py, forge / "forge_image.py", inputs[0], out / "source.png"])
# F01.02: the mask step reads the original upload so the user's own cut-out alpha is kept.
run([py, forge / "forge_mask.py", inputs[0], base / "rgba.png", "--sam2-checkpoint", checkpoint],
    timeout=1800)
# F01.04: the engine's silhouette (1-bit alpha) for orienting the delivered model.
run([py, "-c", "import sys, numpy as n; from PIL import Image as I; "
     "a = n.asarray(I.open(sys.argv[1]).convert('RGBA').getchannel('A')) > 127; "
     "I.fromarray(a).convert('1').save(sys.argv[2], optimize=True)", base / "rgba.png", out / "mask.png"])
# bfloat16 autocast only helps with native AMX/AVX512-BF16; otherwise keep float32.
flags = pathlib.Path("/proc/cpuinfo").read_text()
bf16 = ["--bf16-transformer"] if (FORGE_BF16 and ("amx_bf16" in flags or "avx512_bf16" in flags)) else []  # noqa: F821
run([py, forge / "triposg_cpu.py", tripo_src, weights, base / "rgba.png", out / "model.glb", *bf16],
    timeout=int(8.5 * 3600))  # inside the 9 h session; latents are saved early either way
local = json.loads((out / "model.report.json").read_text())
mask = json.loads((base / "rgba.mask.json").read_text())
report = dict(local, job_id=FORGE_JOB_ID, original_sha256=sha(inputs[0]),  # noqa: F821
              source_sha256=sha(out / "source.png"), mask_sha256=sha(out / "mask.png"), model_revision=tripo_rev,
              background="BiRefNet+SAM2 bridge", mask=mask, visual_accepted=False, editor_accepted=False)
assert report["engine"] == "TripoSG" and report["actual_inference"] is True
(out / "report.json").write_text(json.dumps(report, indent=2))
(out / "model.report.json").unlink()
(out / "model.engine_input.png").unlink(missing_ok=True)
# The raw result is complete above; the mobile step only adds to it.
# Mobile LOD and its gate (OpenMesh BSD-3, VTK BSD, trimesh MIT, Khronos
# validator on a pinned Node wheel). A failed gate only means no mobile.glb:
# the raw model stays the session's result and nothing is substituted.
lod_dir = base / "lod"
try:
    run([py, "-m", "pip", "install", "cmake==3.31.6", "vtk==9.3.1", "nodejs-wheel-binaries==22.12.0"])
    node_dir = subprocess.run([str(py), "-c", "import nodejs_wheel, pathlib; print(pathlib.Path(nodejs_wheel.__file__).parent / 'bin')"],
                              env=env, check=True, capture_output=True, text=True).stdout.strip()
    env["PATH"] = node_dir + ":" + str(venv / "bin") + ":" + env.get("PATH", "")
    # openmesh 1.2.1 ships wheels only for CPython 3.9, so it builds from source here. Its
    # setup.py runs `cmake --version`; in pip's isolated build env the venv's pip-installed
    # cmake wrapper cannot import its own module and exits 1 (every F01.10 session of
    # 2026-11-29 lost its mobile step this way). setuptools and wheel are already in the venv.
    run([py, "-m", "pip", "install", "--no-build-isolation", "openmesh==1.2.1"], timeout=2400)
    npm = pathlib.Path(node_dir).parent / "lib/node_modules/npm/bin/npm-cli.js"
    run([pathlib.Path(node_dir) / "node", npm, "install", "--no-save", "--ignore-scripts", "gltf-validator@2.0.0-dev.3.10"],
        cwd=forge, timeout=900)
    # auto: mobile first, high detail only when the mobile size limit alone fails (user decision 2026-11-30).
    subprocess.run([str(py), str(forge / "triposg_openmesh_lod.py"), str(out / "model.glb"), str(lod_dir), "--profile", "auto"],
                   cwd=forge, env=env, timeout=3600)
    lod = json.loads((lod_dir / "report.json").read_text())
except Exception as error:  # noqa: BLE001 - reported, never hidden
    lod = {"candidate_gate_passed": False, "error": type(error).__name__}
mobile = {"gate_passed": lod.get("candidate_gate_passed") is True, "gates": lod.get("gates"),
          "error": lod.get("error"), "method": lod.get("method"), "profile": lod.get("profile")}
for key in ("triangles", "vertices", "bytes", "vertex_samples", "surface_samples", "area_change_pct",
            "intersecting_pairs_without_shared_vertices", "khronos"):
    mobile[key] = lod.get(key)
if mobile["gate_passed"] and (lod_dir / "candidate.glb").exists():
    # F01.04: exact quarter turns so the photographed side faces the editor's front view,
    # then the Khronos check again on the bytes that are delivered.
    try:
        turned = subprocess.run([str(py), str(forge / "forge_orient.py"), str(lod_dir / "candidate.glb"),
                                 str(out / "mask.png"), str(out / "mobile.glb")],
                                cwd=forge, env=env, check=True, capture_output=True, text=True, timeout=600)
        mobile["orientation"] = json.loads(turned.stdout.strip().splitlines()[-1])
        final = subprocess.run([str(pathlib.Path(node_dir) / "node"), str(forge / "khronos_check.mjs"),
                                str(out / "mobile.glb")], cwd=forge, env=env, capture_output=True, text=True)
        mobile["khronos"] = json.loads(final.stdout.strip().splitlines()[-1])
        if (mobile["khronos"].get("errors"), mobile["khronos"].get("warnings")) != (0, 0):
            raise ValueError("oriented model failed validation")
    except Exception as error:  # noqa: BLE001 - reported, never hidden; no mobile model then
        (out / "mobile.glb").unlink(missing_ok=True)
        mobile.update(gate_passed=False, error="orientation: " + type(error).__name__)
if mobile["gate_passed"] and (out / "mobile.glb").exists():
    # F01.08: colour (photo on the photographed side, TripoSR's colour field elsewhere; MIT,
    # pinned source and weights). On any failure the valid uncoloured model stays and the
    # reason is reported; nothing is invented.
    try:
        tsr_src, tsr_weights = base / "triposr", base / "triposr-weights"
        if not tsr_src.exists():
            run(["git", "clone", "https://github.com/VAST-AI-Research/TripoSR.git", tsr_src])
        run(["git", "-C", tsr_src, "checkout", "--detach", "107cefdc244c39106fa830359024f6a2f1c78871"])
        run([py, "-m", "pip", "install", "imageio==2.36.0", "rembg[cpu]==2.0.61", "onnxruntime==1.20.1"])
        run([py, "-c", "import sys; from huggingface_hub import hf_hub_download as get; "
             "[get('stabilityai/TripoSR', f, revision='5b521936b01fbe1890f6f9baed0254ab6351c04a', local_dir=sys.argv[1]) "
             "for f in ('config.yaml', 'model.ckpt')]", tsr_weights])
        colored = subprocess.run([str(py), str(forge / "forge_color.py"), str(out / "mobile.glb"), str(base / "rgba.png"),
                                  str(base / "mobile.color.glb"), "--triposr-src", str(tsr_src),
                                  "--triposr-weights", str(tsr_weights), "--pitch", str(mobile["orientation"]["pitch"])],
                                 cwd=forge, env=env, capture_output=True, text=True, timeout=1800)
        mobile["color"] = json.loads(colored.stdout.strip().splitlines()[-1])
        if colored.returncode != 0:
            raise ValueError("colour step failed")
        final = subprocess.run([str(pathlib.Path(node_dir) / "node"), str(forge / "khronos_check.mjs"),
                                str(base / "mobile.color.glb")], cwd=forge, env=env, capture_output=True, text=True)
        checked = json.loads(final.stdout.strip().splitlines()[-1])
        if (checked.get("errors"), checked.get("warnings")) != (0, 0) or (base / "mobile.color.glb").stat().st_size > 8_000_000:
            raise ValueError("coloured model failed validation")
        shutil.copyfile(base / "mobile.color.glb", out / "mobile.glb")
        mobile["khronos"] = checked
        mobile["color"]["applied"] = True
    except Exception as error:  # noqa: BLE001 - reported, never hidden; the uncoloured model stays
        mobile.setdefault("color", {}).update(applied=False, error=type(error).__name__)
if mobile["gate_passed"] and (out / "mobile.glb").exists() and mobile.get("color", {}).get("applied"):
    # User list item 11: UV unwrap + baked colour texture as an extra download (textured.glb). The
    # mobile model above is final and untouched; any failure here is reported and nothing else changes.
    try:
        run([py, "-m", "pip", "install", "xatlas==0.0.10"])
        baked = subprocess.run([str(py), str(forge / "forge_texture.py"), str(out / "mobile.glb"), str(base / "rgba.png"),
                                str(base / "textured.glb"), "--pitch", str(mobile["orientation"]["pitch"]),
                                # Same vertex limit as the delivered profile (mobile 30k, high detail 75k).
                                "--max-vertices", "75000" if mobile.get("profile") == "high" else "30000"],
                               cwd=forge, env=env, capture_output=True, text=True, timeout=2400)
        if baked.returncode != 0:
            raise ValueError("texture step failed")
        textured = json.loads(baked.stdout.strip().splitlines()[-1])
        final = subprocess.run([str(pathlib.Path(node_dir) / "node"), str(forge / "khronos_check.mjs"),
                                str(base / "textured.glb")], cwd=forge, env=env, capture_output=True, text=True)
        textured["khronos"] = json.loads(final.stdout.strip().splitlines()[-1])
        if (textured["khronos"].get("errors"), textured["khronos"].get("warnings")) != (0, 0) \
                or (base / "textured.glb").stat().st_size > 8_000_000:
            raise ValueError("textured model failed validation")
        shutil.copyfile(base / "textured.glb", out / "textured.glb")
        textured["glb_sha256"] = hashlib.sha256((out / "textured.glb").read_bytes()).hexdigest()
        textured["glb_bytes"] = (out / "textured.glb").stat().st_size
        mobile["textured"] = textured
    except Exception as error:  # noqa: BLE001 - reported, never hidden; no textured download then
        (out / "textured.glb").unlink(missing_ok=True)
        mobile["textured"] = {"error": type(error).__name__}
if mobile["gate_passed"] and (out / "mobile.glb").exists():
    mobile["glb_sha256"] = hashlib.sha256((out / "mobile.glb").read_bytes()).hexdigest()
    mobile["glb_bytes"] = (out / "mobile.glb").stat().st_size
report["mobile"] = mobile
(out / "report.json").write_text(json.dumps(report, indent=2))
print("FORGE_AUTO_MODEL_READY", flush=True)
