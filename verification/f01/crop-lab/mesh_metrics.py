"""Numerical geometric description, not a calibrated photo accuracy score."""
import json
from pathlib import Path
import sys
import numpy as np
import trimesh

def values(p):
    s=trimesh.load(p,force="scene",process=False)
    m=s.to_geometry()
    assert len(m.faces)>100 and np.isfinite(m.vertices).all() and m.visual.kind=="vertex"
    parts=m.split(only_watertight=False)
    piece=max(parts,key=lambda x:x.area)
    bottom,top=piece.bounds[:,2]
    height=top-bottom
    if height<=0: raise ValueError("Invalid raw Z-up bounds")
    measures={}
    contours={}
    for frac in (.12,.28,.48,.68,.86):
        z=bottom+height*frac
        segments=trimesh.intersections.mesh_plane(piece,[0,0,1],[0,0,z])
        # Include all actual intersection segments in the dominant connected body.
        if len(segments):
            e=np.ptp(segments.reshape(-1,3),axis=0)/height
            measures[str(frac)]=[round(float(v),4) for v in e[:2]]
        section=piece.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
        if section is not None:
            contours[str(frac)]=sorted([(np.ptp(loop,axis=0)[:2]/height).round(4).tolist()
                                        for loop in section.discrete])
    return {"vertices":len(m.vertices),"triangles":len(m.faces),"components":len(parts),
            "main_surface_area_share":round(float(piece.area/m.area),6),
            "watertight":bool(m.is_watertight),"dominant_watertight":bool(piece.is_watertight),
            "raw_xyz_over_height":(m.extents/height).round(5).tolist(),
            "dominant_xyz_over_height":(piece.extents/height).round(5).tolist(),
            "dominant_cross_section_x_y_over_height":measures,
            "cross_section_loop_x_y_over_height":contours,
            "metadata":"Raw TripoSR Z-up. Normalized geometric widths/depths; no absolute real-world size claimed."}

if __name__=="__main__":
    print(json.dumps({Path(x).stem:values(x) for x in sys.argv[1:]},indent=2))

