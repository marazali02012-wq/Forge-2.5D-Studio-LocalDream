#!/usr/bin/env bash
# Local only. Run using the isolated pinned requirements and alpha input.
set -euo pipefail
if [[ $# != 6 ]]; then
  echo "usage: $0 PINNED_CPU_PROBE TRIPOSR_REPO CHECKPOINT_DIR INPUT_IMAGE OUTPUT_ROOT PYTHON" >&2
  exit 2
fi
src=$(realpath "$1")
tripo=$(realpath "$2")
model=$(realpath "$3")
image=$(realpath "$4")
mkdir "$5"
out=$(realpath "$5")
python_bin="$6"
qa=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
printf '%s  %s\n' 71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf "$src" | sha256sum -c -
mkdir -p "$out/source/studio/cloud-ai"
cp "$src" "$out/source/studio/cloud-ai/cpu_probe.py"
(cd "$out/source" && patch --batch --forward -p1 < "$qa/cpu_stage_profile.patch")
export PYTHONPATH="$tripo" FORGE_MODEL_PATH="$model" FORGE_IMAGE="$image"
export FORGE_CPU_THREADS=4 OPENBLAS_NUM_THREADS=1 FORGE_RESOLUTION=128 FORGE_RELAX=1
(time FORGE_OUTPUT="$out/baseline" "$python_bin" "$src") > "$out/baseline.log" 2>&1
(time FORGE_OUTPUT="$out/profiled" "$python_bin" "$out/source/studio/cloud-ai/cpu_probe.py") > "$out/profiled.log" 2>&1
"$python_bin" "$qa/check_profile.py" "$out/baseline" "$out/profiled" | tee "$out/real-ab.json"
