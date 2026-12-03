"""Local F01 experiment. An explicit source-image box is never inferred."""
import math
from PIL import Image
def select_region(image: Image.Image, box=None):
 if box is None:return image
 if not isinstance(box,(tuple,list)) or len(box)!=4:raise ValueError("Expected normalized xyxy")
 if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in box):
  raise ValueError("Finite normalized xyxy values required")
 x0,y0,x1,y1=box
 if not (0<=x0<x1<=1 and 0<=y0<y1<=1):raise ValueError("Region outside source or reversed")
 w,h=image.size; pixels=(math.floor(w*x0),math.floor(h*y0),math.ceil(w*x1),math.ceil(h*y1))
 if min(pixels[2]-pixels[0],pixels[3]-pixels[1])<32:raise ValueError("Region too small for reconstruction")
 return image.crop(pixels)
