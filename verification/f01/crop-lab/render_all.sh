#!/bin/bash
set -eu
D=$(dirname "$(realpath "$0")")
LAB=$(dirname "$D")
args=()
for r in 85 78 90; do
 for x in bust horse; do
  f="$D/$r/$x.glb"; args+=("$f")
  XDG_CONFIG_HOME="$D/config" blender -b -t 2 --python-exit-code 1 --python "$D/render_shape.py" -- "$f" "$D/views/$r/$x" "$D/85/$x.glb" >"$D/$r-$x-render.log" 2>&1
 done
done
NODE_PATH="$LAB/full-lab/node_modules" node "$D/validate.cjs" "${args[@]}" >"$D/khronos.json"
PYTHONPATH="$D" "$LAB/.venv/bin/python" - "$D" <<'PY'
import json, sys
from pathlib import Path
from mesh_metrics import values
d=Path(sys.argv[1]);r={}
for q in (85,78,90):
 for x in ("bust","horse"):
  key=f"{q}/{x}"
  r[key]=values(d/(key+".glb"))
(d/"geometry.json").write_text(json.dumps(r,indent=2)+"\n")
PY
