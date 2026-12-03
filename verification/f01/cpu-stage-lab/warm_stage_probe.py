"""Test existing TripoSR model reuse in one process, never listen or deploy."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

def load_probe(source):
    spec = importlib.util.spec_from_file_location("forge_pinned_profile", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def hashes(directory):
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in ("generated.glb", "relaxed.glb")
            if (directory / name).is_file()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("profiled_probe", "a_image", "a_reference", "b_image", "b_reference", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.out.mkdir()
    probe = load_probe(args.profiled_probe)
    results = []
    for i, (image, reference) in enumerate(((args.a_image, args.a_reference),
                                           (args.b_image, args.b_reference),
                                           (args.a_image, args.a_reference))):
        target = args.out / str(i)
        row = probe.generate(target, str(image), 128, True)
        baseline = json.loads((reference / "report.json").read_text())
        if row["input_sha256"] != baseline["input_sha256"] or not row["real_generation"]:
            raise ValueError("Input mismatch or no real generation")
        current = hashes(target)
        if not current or current != hashes(reference):
            raise ValueError("Output differs from isolated reference")
        if row["model_reused"] != (i > 0):
            raise ValueError("Cache reuse not observed as expected")
        results.append({"order": i, "image": image.name, "model_reused": row["model_reused"],
                        "seconds": row["lab_stage_seconds"], "output_sha256": current})
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
