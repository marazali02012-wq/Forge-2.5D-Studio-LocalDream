"""Verified model cache: pinned weights, SHA-256 before use, atomic writes, offline parts.

Every model file Forge downloads at run time is listed here with its exact SHA-256, size, licence and
sources (official first, then a pinned mirror). A file is returned only after it verifies; a download
that does not verify is deleted and never lands in the cache. For machines without outbound DNS
(Sol, 2026-11-30) the same file can be assembled from split parts (`split -b 24m`), with the same check.

Cache: $FORGE_MODEL_CACHE or ~/.cache/forge-models. A verified file gets a stamp (size, mtime,
sha256) so later runs do not re-hash 150 MB; a changed file no longer matches its stamp and is hashed
again (and refused if it differs).

CLI: python forge_models.py ensure NAME [--cache DIR] [--parts DIR]   -> prints the verified path
     python forge_models.py list
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request

MANIFEST = {
    "sam2.1_hiera_tiny": {
        "file": "sam2.1_hiera_tiny.pt",
        "sha256": "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69",
        "bytes": 156008466,
        "license": "Apache-2.0",
        "urls": [
            "https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt",
            # Official Meta repository on Hugging Face, pinned to a revision.
            "https://huggingface.co/facebook/sam2.1-hiera-tiny/resolve/de431c4043854a71d8101e17995dfe596bf101a5/sam2.1_hiera_tiny.pt",
        ],
    },
}


class IntegrityError(ValueError):
    pass


def cache_dir(override=None):
    return Path(override or os.environ.get("FORGE_MODEL_CACHE") or Path.home() / ".cache/forge-models")


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _stamp(path):
    return path.with_name("." + path.name + ".verified")


def _verified(path, entry):
    stat = path.stat()
    stamp = _stamp(path)
    if stamp.exists():
        try:
            saved = json.loads(stamp.read_text())
            if saved == {"bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": entry["sha256"]}:
                return True
        except ValueError:
            pass
    if stat.st_size != entry["bytes"] or _sha256(path) != entry["sha256"]:
        return False
    stamp.write_text(json.dumps({"bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": entry["sha256"]}))
    return True


def _install(candidate, entry, target):
    """Move a fully written temporary file into place only if it verifies."""
    if candidate.stat().st_size != entry["bytes"] or _sha256(candidate) != entry["sha256"]:
        candidate.unlink(missing_ok=True)
        return False
    os.replace(candidate, target)
    _verified(target, entry)
    return True


def ensure(entry, cache=None, parts=None, timeout=600):
    """Path of the verified file for a manifest entry (or name); downloads or assembles it if missing."""
    if isinstance(entry, str):
        entry = MANIFEST[entry]
    root = cache_dir(cache)
    root.mkdir(parents=True, exist_ok=True)
    target = root / entry["file"]
    if target.exists():
        if _verified(target, entry):
            return target
        raise IntegrityError(f"{target} does not match its pinned SHA-256; delete it to fetch again")
    errors = []
    if parts:
        pieces = sorted(Path(parts).glob("*-part-*")) or sorted(Path(parts).glob("*part*"))
        if pieces:
            with tempfile.NamedTemporaryFile(dir=root, delete=False, prefix=".partial-") as out:
                for piece in pieces:
                    with open(piece, "rb") as f:
                        shutil.copyfileobj(f, out)
            if _install(Path(out.name), entry, target):
                return target
            errors.append(f"parts in {parts} do not match the pinned SHA-256")
    for url in entry["urls"]:
        temp = None
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "ForgeModelCache/1.0"})
            with urllib.request.urlopen(request, timeout=timeout) as response, \
                    tempfile.NamedTemporaryFile(dir=root, delete=False, prefix=".partial-") as out:
                temp = Path(out.name)
                shutil.copyfileobj(response, out, 1 << 20)
            if _install(temp, entry, target):
                return target
            errors.append(f"{url}: bytes do not match the pinned SHA-256")
        except OSError as error:
            errors.append(f"{url}: {type(error).__name__}")
        finally:
            if temp is not None and temp.exists():
                temp.unlink()
    raise IntegrityError("no verified source for " + entry["file"] + ": " + "; ".join(errors))


def main():
    import argparse

    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="command", required=True)
    one = sub.add_parser("ensure")
    one.add_argument("name", choices=sorted(MANIFEST))
    one.add_argument("--cache")
    one.add_argument("--parts", help="directory of split parts for offline installation")
    sub.add_parser("list")
    args = ap.parse_args()
    if args.command == "list":
        print(json.dumps({k: {x: v[x] for x in ("file", "bytes", "sha256", "license")} for k, v in MANIFEST.items()}, indent=1))
        return
    try:
        print(ensure(args.name, args.cache, args.parts))
    except IntegrityError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
