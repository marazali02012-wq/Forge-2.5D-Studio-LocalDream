"""Patch only a disposable copy of the pinned TripoSR source."""
import argparse
import hashlib
from pathlib import Path

EXPECTED = {
    "tsr/system.py": "7aec93e421394ad7c746b6d63a0189532b57b26af9a199fc75ac3bb7c993c94f",
    "tsr/models/nerf_renderer.py": "afe8c12c964078b2c6bb3922d2e30969aa59f7edbacb8cb73d2c3df839dc785f",
}


def change(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Anchor mismatch")
    return source.replace(before, after)


def candidate(root, no_copy=False):
    originals = {name:(root/name).read_bytes() for name in EXPECTED}
    if any(hashlib.sha256(data).hexdigest()!=EXPECTED[name] for name,data in originals.items()):
        raise ValueError("Unexpected TripoSR source")
    system = originals["tsr/system.py"].decode()
    system = change(system, "                    scene_code,\n                )[\"density_act\"]",
                    '                    scene_code,\n'
                    '                    density_only=(resolution == 128 and\n'
                    '                                  os.getenv("FORGE_EXPERIMENT_DENSITY_ONLY") == "1"),\n'
                    '                )["density_act"]')
    renderer = originals["tsr/models/nerf_renderer.py"].decode()
    renderer = change(renderer, "        triplane: torch.Tensor,\n    ) -> Dict[str, torch.Tensor]:",
                      "        triplane: torch.Tensor,\n        *,\n        density_only: bool = False,\n"
                      "    ) -> Dict[str, torch.Tensor]:")
    renderer = change(renderer, "            return net_out\n\n        if self.chunk_size",
                      '            if density_only:\n'
                      '                # Do not retain the unused RGB columns in the chunk list.\n'
                      '                return {"density": net_out["density"].contiguous()}\n'
                      '            return net_out\n\n        if self.chunk_size')
    renderer = change(renderer, '''        net_out["color"] = get_activation(self.cfg.color_activation)(
            net_out["features"]
        )''', '''        if not density_only:
            net_out["color"] = get_activation(self.cfg.color_activation)(
                net_out["features"]
            )''')
    if no_copy:
        renderer = change(renderer, 'net_out["density"].contiguous()', 'net_out["density"]')
    outputs = {"tsr/system.py":system,"tsr/models/nerf_renderer.py":renderer}
    for name, content in outputs.items():
        compile(content,name,"exec")
    for name, content in outputs.items():
        (root/name).write_bytes(content.encode())


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("copy",type=Path)
    p.add_argument("--no-copy",action="store_true")
    a=p.parse_args()
    candidate(a.copy, no_copy=a.no_copy)
