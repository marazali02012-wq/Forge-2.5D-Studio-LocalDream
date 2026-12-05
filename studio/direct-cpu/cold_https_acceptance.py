"""One explicitly requested HTTPS test; never wakes the Box during a dry run."""
import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import signal
import ssl
import stat
import struct
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

ORIGIN = "https://forge-upstash-relay-qa.onrender.com"
ROUTE = ORIGIN + "/v1/generate"
FIXTURE_SHA = "c3be5bb4a9bd3eb8a0fbe0bb81a996206352a4fb4cc8a4923f545cb23ee6531c"
MAX_IN = 5 * 1024 * 1024
MAX_OUT = 8_000_000
DEADLINE = 270
KEY = re.compile(r"[a-f0-9]{64}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_, **__):
        return None


class EvidenceError(ValueError):
    pass


def validated_png(path):
    with path.open("rb") as f:
        data = f.read(MAX_IN+1)
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data)>MAX_IN or sha256(data).hexdigest()!=FIXTURE_SHA:
        raise EvidenceError("unapproved_fixture")
    return data


def token_from(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode) not in (0o400,0o600):
            raise EvidenceError("not_a_private_owner_key_file")
        value=stream.read(67)
    if not re.fullmatch(rb"[a-f0-9]{64}\n?",value):
        raise EvidenceError("invalid_key_file")
    return value.decode("ascii").strip()


@contextmanager
def deadline(seconds):
    def on_alarm(*_):
        raise TimeoutError()
    previous=signal.signal(signal.SIGALRM,on_alarm)
    signal.setitimer(signal.ITIMER_REAL,seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,previous)


def inspect(response):
    if response.headers.get("Content-Type")!="model/gltf-binary":
        raise EvidenceError("not_glb_media")
    size=response.headers.get("Content-Length") or ""
    if not re.fullmatch(r"[0-9]{2,8}",size) or not 28<=int(size)<=MAX_OUT:
        raise EvidenceError("invalid_length")
    body=response.read(int(size)+1)
    if len(body)!=int(size) or struct.unpack_from("<4sII",body)!=(b"glTF",2,len(body)):
        raise EvidenceError("invalid_glb_header")
    count,tag=struct.unpack_from("<II",body,12)
    if tag!=0x4e4f534a or count%4 or not 4<=count<=len(body)-20:
        raise EvidenceError("invalid_glb_json_chunk")
    try:
        doc=json.loads(body[20:20+count])
    except (ValueError,UnicodeError):
        raise EvidenceError("invalid_glb_json") from None
    if not isinstance(doc,dict) or not isinstance(doc.get("meshes"),list) or not doc["meshes"]:
        raise EvidenceError("missing_mesh")
    actual=sha256(body).hexdigest()
    claimed=response.headers.get("X-Forge-GLB-SHA256") or ""
    if not KEY.fullmatch(claimed) or not hmac.compare_digest(actual,claimed):
        raise EvidenceError("checksum_mismatch")
    return body,actual


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def probe(data,token,transport=None):
    if not KEY.fullmatch(token):
        raise EvidenceError("invalid_key_file")
    req=Request(ROUTE,data=data,headers={"Origin":ORIGIN,"Authorization":"Bearer "+token,
                                         "Content-Type":"image/png","Cache-Control":"no-store"})
    opener=transport or build_opener(NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    record={"route":"isolated_https_qa","started_utc":stamp(),"attempts":1,
            "fixture_sha256":sha256(data).hexdigest(),"cold_start":"not_classified_without_box_evidence",
            "success":False}
    start=time.monotonic()
    body=None
    try:
        with deadline(DEADLINE), closing(opener.open(req,timeout=DEADLINE)) as response:
            record["http_status"]=response.status
            if response.status!=200:
                raise EvidenceError("unexpected_http_status")
            body,glb_hash=inspect(response)
            record.update(bytes=len(body),sha256=glb_hash,success=True,structural_check=True)
    except HTTPError as e:
        record.update(http_status=e.code,error="http_rejected")
        e.close()
    except EvidenceError as e:
        record["error"]=str(e)
    except (TimeoutError,URLError,ssl.SSLError,OSError):
        # Do not print upstream response bodies or request details containing secrets.
        record["error"]="transport_or_deadline"
    record.update(finished_utc=stamp(),seconds=round(time.monotonic()-start,3))
    record["within_five_minutes"]=record["success"] and record["seconds"]<300
    return record,body if record["success"] else None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--token-file",type=Path,required=True)
    p.add_argument("--out",type=Path)
    p.add_argument("--execute",action="store_true",help="Allow exactly one request to the protected test service.")
    args=p.parse_args()
    try:
        image=validated_png(args.fixture)
        token=token_from(args.token_file)
    except (EvidenceError,OSError):
        print('{"success":false,"error":"invalid_fixture_or_private_credentials"}')
        return 2
    if not args.execute:
        print('{"dry_run":true,"attempts":0,"fixture_and_key_file_valid":true}')
        return 0
    if args.out is None:
        p.error("--out new private result directory is required with --execute")
    args.out.mkdir(mode=0o700,exist_ok=False)
    record,glb=probe(image,token)
    if glb:
        (args.out/"first.glb").write_bytes(glb)
    (args.out/"result.json").write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps(record))
    return 0 if glb else 1


if __name__=="__main__":
    raise SystemExit(main())
