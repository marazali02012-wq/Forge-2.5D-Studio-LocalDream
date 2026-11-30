"""F01 diagnostic flags, never a visual quality certificate or geometry repair."""
import argparse,json,math
from pathlib import Path

def assess(orientation,surface):
    scores=orientation['scores'];sides=('front','left','back','right')
    if set(scores)!=set(sides) or any(not math.isfinite(v) or not 0<=v<=1 for v in scores.values()):raise ValueError('invalid orientation scores')
    chosen=orientation['chosen'];opposite=sides[(sides.index(chosen)+2)%4];best=max(scores.values())
    reasons=[]
    if best<.65:reasons.append('low_silhouette_agreement')
    if abs(scores[chosen]-scores[opposite])<.05:reasons.append('front_back_ambiguous')
    if not surface['watertight']:reasons.append('open_surface')
    if surface['components']>1:reasons.append('disconnected_surfaces')
    return {'review_required':True,'quality_approved':False,'best_mask_iou':best,'selected_opposite_gap':abs(scores[chosen]-scores[opposite]),'components':surface['components'],'reasons':reasons,'diagnostic_thresholds':{'silhouette':.65,'opposite_gap':.05},'automatic_photo_projection_allowed':False}

def review(root):
    o=json.loads((root/'orientation.json').read_text());m=json.loads((root/'connected-surfaces.json').read_text())['model.glb'];result=assess(o,m)
    (root/'quality-review.json').write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(review(a.root)))
