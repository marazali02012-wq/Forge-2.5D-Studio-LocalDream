"""Run with blender -b -P. Open each downloaded GLB independently and evaluate its skinned mesh."""
import bpy
import json
import os
from pathlib import Path

root = Path(os.environ.get("FORGE_QA_OUTPUT", "evidence34"))
results = {}
for path in sorted(root.rglob("*.glb")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
    assert "FINISHED" in result
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    rigs = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    bpy.context.scene.frame_set(8)
    deps = bpy.context.evaluated_depsgraph_get()
    counts = [len(obj.evaluated_get(deps).data.vertices) for obj in meshes]
    assert sum(counts) > 0
    if path.parent == root:
        assert len(rigs) == 1 and len(rigs[0].data.bones) == 26
        assert len(bpy.data.actions) >= 4
    results[str(path.relative_to(root))] = {"vertices_per_mesh": counts, "bones": [len(r.data.bones) for r in rigs],
                                             "actions": [action.name for action in bpy.data.actions]}
    (root/"blender.json").write_text(json.dumps(results, indent=2))
