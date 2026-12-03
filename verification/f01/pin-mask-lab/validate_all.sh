#!/bin/bash
set -eu
D=$(dirname "$(realpath "$0")")
LAB=$(dirname "$D")
export NODE_PATH="$LAB/full-lab/node_modules" FORGE_LAB_NODE_MODULES="$LAB/full-lab/node_modules" PLAYWRIGHT_BROWSERS_PATH="$LAB/full-lab/pw-browsers"
args=()
for label in stock clean-natural clean-fixed; do
 f="$D/$label/horse.glb"
 [ -e "$f" ] || { [ "$label" = clean-fixed ] && continue; exit 1; }
 args+=("$f")
 XDG_CONFIG_HOME="$D/config" blender -b -t 2 --python-exit-code 1 --python "$D/render_shape.py" -- "$f" "$D/views/$label" "$D/stock/horse.glb" >"$D/$label-render.log" 2>&1
 node "$D/editor_check.mjs" "$LAB/full-lab/Forge_R70_34_Studio.html" "$D/$label" "$D/editor-$label" >"$D/editor-$label.json"
done
node "$D/validate.cjs" "${args[@]}" >"$D/khronos.json"
PYTHONPATH="$D" "$LAB/.venv/bin/python" - "$D" "${args[@]}" <<'PY'
from pathlib import Path
from mesh_metrics import values
import json,sys
d=Path(sys.argv[1]);r={Path(p).parent.name:values(p) for p in sys.argv[2:]}
(d/"geometry.json").write_text(json.dumps(r,indent=2)+"\n")
PY
