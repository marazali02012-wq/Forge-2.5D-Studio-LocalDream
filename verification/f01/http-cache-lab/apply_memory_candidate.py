"""Construct an experimental loader variation from the exact pinned source."""
import argparse
from pathlib import Path
from http_ab import PINNED_IMPORTS, sha

ORIGINAL = '    model = TSR.from_pretrained(source, config_name="config.yaml", weight_name="model.ckpt").eval().to("cpu")'
CANDIDATE = '''    from omegaconf import OmegaConf
    cfg = OmegaConf.load(pathlib.Path(source) / "config.yaml")
    OmegaConf.resolve(cfg)
    model = TSR(cfg)
    # ZIP-based pinned state dict. Do not copy it into a second weight allocation.
    weights = torch.load(pathlib.Path(source) / "model.ckpt", map_location="cpu",
                         weights_only=True, mmap=True)
    model.load_state_dict(weights, strict=True, assign=True)
    model = model.eval().to("cpu")'''


def candidate(data):
    if sha(data) != PINNED_IMPORTS["cpu_probe.py"]:
        raise ValueError("Unexpected baseline model loader")
    source = data.decode("utf-8")
    if source.count(ORIGINAL) != 1:
        raise ValueError("Expected one loader anchor")
    updated = source.replace(ORIGINAL, CANDIDATE)
    compile(updated, "cpu_probe.py", "exec")
    return updated.encode("utf-8")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("staged_cpu_probe",type=Path)
    f=p.parse_args().staged_cpu_probe
    f.write_bytes(candidate(f.read_bytes()))
