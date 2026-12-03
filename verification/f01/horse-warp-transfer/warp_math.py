"""A piecewise-linear lattice deformation; zero outside the signed lower slab."""
import numpy as np
LOW,LOW_IN,HIGH_IN,HIGH=-.60,-.48,-.29,-.11

def weights(z):
    return np.minimum(np.clip((z-LOW)/(LOW_IN-LOW),0,1),
                      np.clip((HIGH-z)/(HIGH-HIGH_IN),0,1))

def phase_nodes(radius, count):
    z=np.linspace(-radius,radius,count,dtype=np.float32)
    w=weights(z)
    delta=np.float32(radius/(count-1))
    new=z+delta*w
    if not np.all(np.diff(new)>0) or w[0]!=0 or w[-1]!=0:
        raise ValueError("Folded or open warp")
    return z,w,delta

def mapped_vertices(v,radius,count):
    # Marching cube output is interpolated in the original voxel cell; apply
    # that cell's same affine mapping using adjacent cached weights.
    z,w,delta=phase_nodes(radius,count)
    x=np.interp(v[:,2],z,w).astype(np.float32)
    return v+delta*x[:,None]

