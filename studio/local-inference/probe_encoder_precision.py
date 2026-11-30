"""Research-only precision A/B. Existing INT8 defaults are not changed.
FP32 is intentionally not a mobile product tier. Exact upstream commit + LFS digest.
"""
import argparse,hashlib,json,re,sys,urllib.request
from pathlib import Path
import probe_full_int8 as probe

FP32="triposr_encoder.onnx"
def fp32_metadata():
    url=f"{probe.BASE}/api/models/{probe.REPO}/revision/{probe.REV}?blobs=true"
    with urllib.request.urlopen(url,timeout=45) as response:
        meta=json.load(response)
    if meta.get("sha")!=probe.REV:raise ValueError("upstream revision mismatch")
    item=next(x for x in meta["siblings"] if x["rfilename"]==FP32)
    size=item.get("size");sha=item.get("lfs",{}).get("sha256","")
    if not isinstance(size,int) or not 1_000_000_000<size<=1_800_000_000 or not re.fullmatch(r"[0-9a-f]{64}",sha):raise ValueError("unexpected FP32 LFS metadata")
    return item

def run():
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--tier",choices=["int8","fp32"],required=True)
    a,rest=p.parse_known_args()
    if a.tier=="fp32":
        item=fp32_metadata()
        original=probe.download
        # Only this experimental process can admit the pinned FP32 file.
        def download(rev,entry,folder,offline=False):
            if entry["rfilename"]!=FP32:return original(rev,entry,folder,offline)
            if rev!=probe.REV or entry!=item:raise ValueError("FP32 pin mismatch")
            size=item["size"];expected=item["lfs"]["sha256"];path=folder/FP32
            if path.exists() and path.stat().st_size==size:
                with path.open("rb") as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()==expected:return path,{"name":FP32,"bytes":size,"sha256":expected}
            if offline:raise ValueError("missing verified FP32 cache")
            partial=path.with_suffix(".onnx.part");digest=hashlib.sha256();n=0
            try:
                with urllib.request.urlopen(f"{probe.BASE}/{probe.REPO}/resolve/{rev}/{FP32}",timeout=120) as response,partial.open("wb") as f:
                    while True:
                        chunk=response.read(1024*1024)
                        if not chunk:break
                        n+=len(chunk)
                        if n>size:raise ValueError("FP32 download exceeds pinned size")
                        digest.update(chunk);f.write(chunk)
                if n!=size or digest.hexdigest()!=expected:raise ValueError("FP32 LFS integrity failure")
                partial.replace(path)
            finally:
                if partial.exists():partial.unlink()
            return path,{"name":FP32,"bytes":n,"sha256":expected}
        # Preserve decoder download allow-list in probe.download.
        old_names=probe.NAMES
        probe.PINNED={**probe.PINNED,FP32:item}
        probe.NAMES=(FP32,old_names[1])
        probe.download=download
    sys.argv=[sys.argv[0],*rest]
    probe.main()
if __name__=="__main__":run()
