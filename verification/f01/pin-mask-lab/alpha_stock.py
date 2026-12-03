"""Capture stock TripoSR foreground before the 85% framing step."""
from pathlib import Path
from PIL import Image,ImageOps
from tsr.utils import remove_background
from cpu_probe import mask_session
import hashlib,sys

def run(d):
    p=d/"horse-input.jpg"
    assert hashlib.sha256(p.read_bytes()).hexdigest()=="fbe600139a792bfb93f20bcc85f815654dd4bdb046abc5482eb8ce1857902370"
    with Image.open(p) as im:
        src=ImageOps.exif_transpose(im).convert("RGBA")
        src.thumbnail((768,768))
    fg=remove_background(src,mask_session())
    fg.save(d/"stock.png")
    fg.getchannel("A").save(d/"stock-alpha.png")

if __name__=="__main__": run(Path(sys.argv[1]))
