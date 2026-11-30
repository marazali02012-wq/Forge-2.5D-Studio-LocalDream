"""Compare precision only; identical mask, framing, resolution and decoder."""
import argparse,json,hashlib
from pathlib import Path
from compare_field_detail import assess

def main(root):
    report={}
    for obj in ("chair","flamingo"):
        truth=root/"fixtures"/(obj+"-gradient")/"truth.png"
        for tier in ("int8","fp32"):
            for rep in (1,2):
                path=root/obj/f"{tier}-r{rep}"/"model.glb"
                raw=json.loads((path.parent/"full-report.json").read_text())
                row=assess(path,truth)
                row.update(encoder=raw["weights"][0],decoder=raw["weights"][1],mask_sha256=raw["mask_sha256"],encoder_seconds=raw["encoder_seconds"],source_canvas_sha256=hashlib.sha256((path.parent/"source.png").read_bytes()).hexdigest())
                report[f"{obj}/{tier}-r{rep}"]=row
        cases=[v for k,v in report.items() if k.startswith(obj+"/")]
        if len({v["mask_sha256"] for v in cases})!=1 or len({v["source_canvas_sha256"] for v in cases})!=1 or len({v["decoder"]["sha256"] for v in cases})!=1:raise ValueError("precision comparison inputs differ")
    (root/"precision-ab.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);main(p.parse_args().root)
