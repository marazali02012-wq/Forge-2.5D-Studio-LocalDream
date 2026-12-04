from pathlib import Path
from PIL import Image, ImageDraw
p=Path('hayvan-10-191986.jpg')
with Image.open(p) as img:
    im=img.convert('RGBA')
assert im.size==(600,389)
# Actual plaque outline; leave original object and relief RGB bytes untouched.
v=[(8,5),(596,14),(590,377),(9,370)]
mask=Image.new('L',im.size)
ImageDraw.Draw(mask).polygon(v,fill=255)
im.putalpha(mask)
im.save('hayvan-10-191986-plate-a.png')
