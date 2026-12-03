"""Unit checks use synthetic metrics; real generation is tested separately."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from check_profile import verify

def main():
    with TemporaryDirectory() as directory:
        p, q = [Path(directory) / x for x in ("a", "b")]
        a = dict(real_generation=True, input_sha256="same", vertices=1, faces=2,
                 watertight=True, relaxation=None, normals_exported=True, vertex_color=True)
        for root in (p, q):
            root.mkdir()
            (root / "report.json").write_text(json.dumps(a))
            (root / "generated.glb").write_bytes(b"unit test sentinel, not a GLB")
        try:
            verify(p, q)
        except KeyError as err:
            assert err.args == ("lab_stage_seconds",)
        else:
            raise AssertionError("Old report accepted as stage telemetry")
        a["lab_stage_seconds"] = dict(imports=1, prepare=1, load=1, forward=1,
            extract=1, winding_and_export=1, relax_and_check=1, reimport_and_check=1, generate_total=7)
        (q / "report.json").write_text(json.dumps(a))
        verify(p, q)
        for case in ("overlap", "mismatched_bytes"):
            if case == "overlap":
                a["lab_stage_seconds"]["generate_total"] = 4
                (q / "report.json").write_text(json.dumps(a))
            else:
                a["lab_stage_seconds"]["generate_total"] = 7
                (q / "report.json").write_text(json.dumps(a))
                (q / "generated.glb").write_bytes(b"different")
            try:
                verify(p, q)
            except AssertionError as err:
                if case == "mismatched_bytes":
                    assert err.args == ("generated.glb",)
            else:
                raise RuntimeError(case)
    print("3/3 stage-telemetry checks passed, no model claimed")

if __name__ == "__main__":
    main()
