"""Executable guards for the offline region-selection experiment."""
from PIL import Image
from region_input import select_region
im=Image.new("RGBA",(200,150),(50,110,80,255))
before=im.tobytes()
assert select_region(im) is im
assert select_region(im,(0.,0.,1.,1.)).tobytes()==before
assert select_region(im,(.25,.20,.75,.80)).size==(100,90)
assert im.tobytes()==before
bad=[(0,.5,0,.9),(-.1,0,.4,.5),(0,0,float("nan"),1),(False,0,.4,.5),(.1,.1,.12,.12),(1,2,3)]
for b in bad:
 try:select_region(im,b)
 except ValueError:pass
 else:raise AssertionError(b)
print("Original remains byte-identical without region; full selection and bounds guards passed.")
