"""Build deterministic Forge release and rollback ZIPs. No external action."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from build_static_pilot import PIN, package

MAX_BYTES = 30_000_000
ROOT = "index.html"
ADD = "3d-test/index.html"


def digest(data):
    return sha256(data).hexdigest()


def archive(path, entries):
    with ZipFile(path, "x") as z:
        for name, data in entries:
            h = ZipInfo(name, (2026, 12, 5, 0, 0, 0))
            h.external_attr = 0o100644 << 16
            z.writestr(h, data, compress_type=ZIP_DEFLATED, compresslevel=7)
    if path.stat().st_size >= MAX_BYTES:
        raise ValueError("Archive exceeds 30 MB.")
    with ZipFile(path) as z:
        expected = [name for name, _ in entries]
        if z.namelist() != expected or z.testzip() is not None:
            raise ValueError("Archive contents or CRC differ.")
        for name, data in entries:
            if z.read(name) != data:
                raise ValueError("Release bytes differ.")
    return {"name":path.name,"bytes":path.stat().st_size,"sha256":digest(path.read_bytes()),"members":expected}


def bundle(baseline, out):
    if digest(baseline) != PIN:
        raise ValueError("Exact published R70.34 baseline is required.")
    if out.exists():
        raise FileExistsError("Choose a new output directory.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".forge-release-") as work:
        t=Path(work)
        result=t/"result"
        result.mkdir(mode=0o700)
        metadata=package(baseline,t/"tree")
        candidate=(t/"tree"/ADD).read_bytes()
        root=(t/"tree"/ROOT).read_bytes()
        if root!=baseline or digest(candidate)!=metadata["pilot_sha256"]:
            raise ValueError("Candidate failed byte verification.")
        a=archive(result/"Forge-Studio-Pilot.zip",[(ROOT,root),(ADD,candidate)])
        r=archive(result/"Forge-Studio-Rollback-R70.34.zip",[(ROOT,baseline)])
        metadata.update(candidate_zip=a,rollback_zip=r,safe_to_publish=False)
        record=json.dumps(metadata,sort_keys=True,indent=2)+"\n"
        (result/"CHECKSUMS.json").write_text(record)
        result.rename(out)
    return metadata


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("published_html",type=Path)
    parser.add_argument("destination",type=Path)
    a=parser.parse_args()
    print(json.dumps(bundle(a.published_html.read_bytes(),a.destination),sort_keys=True,indent=2))
