"""Collect the TRELLIS.2 live run's measurements into one summary with explicit pass/fail per criterion.

Reads test-sonuclari/trellis2-live/{report.json, khronos_raw.json, editor_mesh.json,
khronos_editor.json, editor_import.json, editor_colour.json} (whichever exist) and
writes summary.json. Exit 1 unless a GLB was generated in this run AND the editor
chain (conversion, Khronos 0/0, import, colour-preserving export) passed. The raw
GLB's own Khronos result is reported as measured; it does not hide or replace the
editor result.
"""
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent.parent / "test-sonuclari" / "trellis2-live"


def load(name):
    path = OUT / name
    if not path.exists():
        return None
    text = path.read_text().strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(text.splitlines()[-1])     # tools that print progress before the JSON line


def main():
    report, raw_k, mesh, editor_k = load("report.json") or {}, load("khronos_raw.json"), load("editor_mesh.json"), load("khronos_editor.json")
    imported, colour = load("editor_import.json"), load("editor_colour.json")
    criteria = {
        "real_glb_generated_this_run": report.get("glb_produced") is True and report.get("uses_mock") is False,
        "raw_glb_khronos_errors": None if raw_k is None else raw_k.get("errors"),
        "raw_glb_khronos_warnings": None if raw_k is None else raw_k.get("warnings"),
        "editor_model_within_budget": bool(mesh) and mesh["editor"]["triangles"] <= 60000 and mesh["editor"]["vertices"] <= 30000,
        "editor_model_khronos_clean": bool(editor_k) and (editor_k.get("errors"), editor_k.get("warnings")) == (0, 0),
        "editor_import_ok": bool(imported) and imported.get("jsErrors") == 0 and imported.get("KhronosErrors") == 0,
        "editor_export_keeps_colours": bool(colour) and colour.get("max_colour_error", 1) < 1e-4,
    }
    summary = {"space": report.get("space"), "refusal": report.get("refusal"), "error": report.get("error"),
               "generation_seconds": report.get("generation_seconds"), "stages_seconds": report.get("stages_seconds"),
               "glb_bytes": report.get("glb_bytes"), "glb_sha256": report.get("glb_sha256"), "glb": report.get("glb"),
               "editor_mesh": mesh, "editor_import": imported, "editor_colour": colour, "criteria": criteria}
    passed = all(criteria[k] is True for k in ("real_glb_generated_this_run", "editor_model_within_budget",
                                               "editor_model_khronos_clean", "editor_import_ok",
                                               "editor_export_keeps_colours"))
    summary["chain_passed"] = passed
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
