#!/usr/bin/env bash
# Real private-network-free TripoSR ABBA benchmark. Model and assets already installed.
set -euo pipefail
if [[ $# != 6 ]]; then echo "usage: $0 probe.py python triposr checkout-weights input.png output" >&2; exit 2; fi
probe=$1 python=$2 source=$3 model=$4 image=$5 out=$6
test "$(sha256sum "$probe" | cut -d' ' -f1)" = 767c9d087e608f63b84840dafe2618c76388e719b1d73a76479554fd4bc5aee3
: "${HF_HOME:?set the verified local DINO cache}" "${U2NET_HOME:?set the verified local mask directory}"
mkdir "$out"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONPATH="$source" FORGE_MODEL_PATH="$model" FORGE_IMAGE="$image" FORGE_RESOLUTION=128 OPENBLAS_NUM_THREADS=1
for leg in 2a 4a 4b 2b; do
  mkdir "$out/$leg"
  start=$(date +%s%N)
  FORGE_CPU_THREADS="${leg%?}" FORGE_OUTPUT="$out/$leg" "$python" "$probe" > "$out/$leg/log.txt" 2>&1
  end=$(date +%s%N)
  echo "$start $end" > "$out/$leg/process_time_ns.txt"
done
python3 "$(dirname "$0")/summarize_threads.py" "$out" > "$out/repeats.json"
