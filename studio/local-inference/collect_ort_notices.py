"""Collect version-specific ONNX Runtime notices from official releases.
No fabricated license or unrelated version; fail closed. Record source and hashes."""
import hashlib,json,sys,urllib.request,urllib.error,zipfile
from pathlib import Path
VERSION="1.22.0"
NAMES=("LICENSE","ThirdPartyNotices.txt")
def check(name,data):
    if not 100<len(data)<2_000_000:raise ValueError("unexpected license size")
    t=data.decode("utf-8-sig").lower()
    if name=="LICENSE" and ("permission is hereby granted" not in t or "microsoft" not in t):raise ValueError("invalid MIT license")
    if name=="ThirdPartyNotices.txt" and not ("third party" in t or "third-party" in t):raise ValueError("invalid notices")
    return data
def main(dst,pkg,wheel_dir):
    meta=json.loads((pkg/"package.json").read_text())
    if meta.get("version")!=VERSION or meta.get("license")!="MIT":raise ValueError("npm identity mismatch")
    result={}
    # Prefer original published npm notices, including nested paths.
    for name in NAMES:
        candidates=[p for p in pkg.rglob("*") if p.is_file() and p.name.lower()==name.lower()]
        for p in candidates:
            try:result[name]=(check(name,p.read_bytes()),"npm:"+str(p.relative_to(pkg)));break
            except (ValueError,UnicodeError):continue
    # npm registry gitHead identifies the original source snapshot if present.
    refs=[]
    try:
        with urllib.request.urlopen("https://registry.npmjs.org/onnxruntime-web/"+VERSION,timeout=15) as f:
            m=json.load(f)
        rev=m.get("gitHead","")
        import re
        if m.get("version")==VERSION and re.fullmatch("[a-f0-9]{40}",rev):refs.append(rev)
    except Exception:pass
    refs.append("v"+VERSION)
    for name in NAMES:
        if name in result:continue
        for ref in refs:
            url="https://raw.githubusercontent.com/microsoft/onnxruntime/"+ref+"/"+name
            try:
                with urllib.request.urlopen(url,timeout=15) as f:data=f.read(2_000_001)
                result[name]=(check(name,data),url);break
            except (OSError,ValueError,UnicodeError):continue
    # The official same-version Python wheel carries the upstream runtime
    # notices. Preserve them separately and label their provenance accurately.
    if len(result)<len(NAMES):
        wheels=list(wheel_dir.glob("onnxruntime-"+VERSION+"-*.whl"))
        if len(wheels)!=1:raise ValueError("same-version official wheel missing")
        with zipfile.ZipFile(wheels[0]) as z:
            metas=[n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
            if len(metas)!=1 or "Version: "+VERSION+"\n" not in z.read(metas[0]).decode():raise ValueError("wheel version mismatch")
            for name in NAMES:
                if name in result:continue
                entries=[n for n in z.namelist() if n.split("/")[-1].lower()==name.lower()]
                for n in entries:
                    try:result[name]=(check(name,z.read(n)),"PyPI official runtime wheel "+wheels[0].name+":"+n);break
                    except (ValueError,UnicodeError):continue
    if set(result)!=set(NAMES):raise ValueError("official same-version license/notice unavailable")
    dst.mkdir(parents=True,exist_ok=True)
    provenance={}
    for name,(data,source) in result.items():
        (dst/name).write_bytes(data)
        provenance[name]={"source":source,"sha256":hashlib.sha256(data).hexdigest()}
    (dst/"NOTICE-SOURCES.json").write_text(json.dumps(provenance,indent=2))
    print(json.dumps(provenance,indent=2))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
