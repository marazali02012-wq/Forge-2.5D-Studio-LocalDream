#!/usr/bin/env bash
set -euo pipefail

# Render's existing build command copies this filename to dist/index.html.
root=$(git rev-parse --show-toplevel)
revision=dc9730cdeca630b61260a123e9568d3555780d23
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT

if ! git -C "$root" cat-file -e "$revision^{commit}"; then
  git -C "$root" fetch --no-tags --depth=1 https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream.git "$revision"
fi

git -C "$root" archive "$revision" Forge_R70_17_Offline_3D_Modeler.html \
  studio/cloud-ai/{ai_import_patch.mjs,connected_patch.mjs,MODEL_VIEWER_LICENSE.txt,rig_dialog.html,rig_viewer.js} \
  | tar -x -C "$stage"
(
  cd "$stage"
  node studio/cloud-ai/ai_import_patch.mjs
  node studio/cloud-ai/connected_patch.mjs
)
editor="$stage/Forge_R70_29_AI_Connected.html"
if [[ "${FORGE_STUDIO_DISABLE_CANARY:-}" == 1 ]]; then
  printf '%s  %s\n' 1408ee749aba12de378078d47395bcbfd2803f28015e7b39bb5c7dbc09b63516 "$editor" | sha256sum --check
  rm -rf -- "$root/dist/3d-test"
else
  python3 "$root/studio/direct-cpu/release/build_static_pilot.py" "$editor" "$root/dist" --canary
fi
cp "$editor" "$root/Forge_R70_29_AI_Connected.html"
