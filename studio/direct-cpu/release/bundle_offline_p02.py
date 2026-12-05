"""Package the separately labelled offline preview, not a live deployment."""
from argparse import ArgumentParser
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editor_ui.build import build, ROOT as UI
from bundle_static_pilot import archive

HERE=Path(__file__).resolve().parent
ASSET_SHA="3a52c98feec7d160474e3322fe4df3ddcc884b1ef8507770d5f1b5a7d095c3e5"
NAME="Forge-Studio-P02-Telefon-Deneme.zip"
MODEL="Forge-P02-Gercek-Test.glb"
README="""FORGE STUDIO P02 | Telefon denemesi
1. ZIP'i çıkart ve index.html'i tarayıcıda aç.
2. P02 ekranında Test modelini editörde aç veya Test GLB indir.
3. Fotoğraf seçersen yalnız önizleme görünür. Fotoğraf gönderilmez.
4. Bu paket canlı üretim motoru değildir. GLB, daha önce TripoSR ile
   gerçekten oluşturulan 14.284 üçgenli test örneğidir. Ana siteyi değiştirmez.
""".encode()


def replace_once(txt,old,new):
    if txt.count(old)!=1:
        raise ValueError("Cannot safely add offline preview.")
    return txt.replace(old,new,1)


def make(base,asset):
    if sha256(asset).hexdigest()!=ASSET_SHA:
        raise ValueError("Use the previously verified TripoSR GLB.")
    src=build(base).decode()
    src=replace_once(src,"<b>FORGE R70.34</b>","<b>FORGE STUDIO P02</b>")
    src=replace_once(src,(UI/"panel.html").read_text(),(HERE/"offline_panel.html").read_text())
    js=(HERE/"offline_panel.js").read_text()
    js=replace_once(js,"__SAMPLE_GLTF__",base64.b64encode(asset).decode())
    return replace_once(src,(UI/"panel.js").read_text(),js).encode()


def main():
    p=ArgumentParser(description=__doc__)
    for name in ("baseline","model","destination"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    model=a.model.read_bytes()
    page=make(a.baseline.read_bytes(),model)
    a.destination.mkdir(mode=0o700)
    (a.destination/"index.html").write_bytes(page)
    proof=archive(a.destination/NAME,[("index.html",page),(MODEL,model),("OKU-BENI.txt",README)])
    proof.update(version="P02",live=False,glb_sha256=ASSET_SHA,html_sha256=sha256(page).hexdigest())
    (a.destination/"manifest.json").write_text(json.dumps(proof,indent=2)+"\n")
    print(json.dumps(proof))


if __name__=="__main__":main()
