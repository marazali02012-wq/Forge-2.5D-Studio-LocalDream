"""Fetch or import only Forge's four pinned, verified model assets."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

from runtime import ASSETS, check_file

SIZES={"config.yaml":987,"model.ckpt":1677246742,"u2netp.onnx":4574861,"dino-config.json":454}


def verified(path, digest, size):
    if not path.is_file():
        raise ValueError(f"Model dosyası eksik: {path.name}")
    if path.stat().st_size != size:
        raise ValueError(f"Model dosyası boyutu yanlış: {path.name}")
    return check_file(path,digest)


def publish_asset(destination,digest,size,source):
    """Stage on the same filesystem; never expose partial or wrong final bytes."""
    if destination.exists() or destination.is_symlink():
        verified(destination,digest,size)
        return
    total=0
    hasher=sha256()
    with tempfile.NamedTemporaryFile(dir=destination.parent,prefix=f".{destination.name}.",suffix=".part") as tmp:
        while chunk:=source.read(1024*1024):
            total+=len(chunk)
            if total>size:
                raise ValueError(f"Model dosyası beklenen boyutu aştı: {destination.name}")
            hasher.update(chunk)
            tmp.write(chunk)
        if total!=size or hasher.hexdigest()!=digest:
            raise ValueError(f"Model dosyası eksik veya SHA-256 hatalı: {destination.name}")
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name,destination)
        except FileExistsError:
            verified(destination,digest,size)


def prepare(destination,source_directory,download):
    if download or source_directory is not None:
        destination.mkdir(parents=True,exist_ok=True)
    records=[]
    for filename,(digest,url,_) in ASSETS.items():
        target=destination/filename
        size=SIZES[filename]
        disposition="verified"
        if not (target.exists() or target.is_symlink()):
            if source_directory is not None:
                with (source_directory/filename).open("rb") as source:
                    publish_asset(target,digest,size,source)
                disposition="imported"
            elif download:
                with closing(urlopen(url,timeout=60)) as source:
                    publish_asset(target,digest,size,source)
                disposition="downloaded"
        verified(target,digest,size)
        records.append({"file":filename,"bytes":size,"sha256":digest,"status":disposition})
    return records


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--destination",type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify-only",action="store_true")
    mode.add_argument("--from-directory",type=Path)
    mode.add_argument("--download",action="store_true",help="Yalnız ilk varlık indirmesi için ağ kullan")
    a=p.parse_args()
    try:
        print(json.dumps({"ready":True,"assets":prepare(a.destination,a.from_directory,a.download)},indent=2))
    except (OSError,ValueError) as e:
        p.error(str(e))


if __name__=="__main__":
    main()
