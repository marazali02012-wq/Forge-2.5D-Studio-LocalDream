"""Forge lab: CPU edge-aware alpha refinement and guided GrabCut.
OpenCV 4.11, Apache-2.0. No pretrained weights required for these tools.
These functions refine 2D cutouts; they never claim semantic or 3D parts.
"""
import argparse, hashlib, json, time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

def refine_edges(rgb, alpha, radius=4, epsilon=0.0025):
    if rgb.shape[:2]!=alpha.shape or rgb.ndim!=3 or rgb.shape[2]!=3 or rgb.dtype!=np.uint8 or alpha.dtype!=np.uint8:
        raise ValueError("expected RGB and aligned uint8 alpha")
    if not 1<=radius<=16: raise ValueError("radius out of bounds")
    if not (np.any(alpha>=242) and np.any(alpha<=13)):raise ValueError("alpha requires confident foreground and background")
    guide=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)/255
    p=alpha.astype(np.float32)/255
    k=(radius*2+1,)*2
    def mean(x):return cv2.boxFilter(x,cv2.CV_32F,k,normalize=True,borderType=cv2.BORDER_REFLECT)
    g=mean(guide);mp=mean(p)
    a=(mean(guide*p)-g*mp)/(np.maximum(mean(guide*guide)-g*g,0)+epsilon)
    b=mp-a*g
    q=np.clip(mean(a)*guide+mean(b),0,1)
    # The network is authoritative in confident areas, and the filter must not
    # move weak hair/spokes by a hard erosion. Keep low-confidence edits bounded.
    q=np.clip(q,p-.12,p+.12)
    q=np.where((alpha<=13)|(alpha>=242),p,q)
    return np.rint(q*255).astype(np.uint8)

def guided_cut(rgb, prior, positive, negative, iterations=2):
    """Foreground/background strokes are bool arrays, not guessed semantic labels."""
    if rgb.shape[:2]!=prior.shape or positive.shape!=prior.shape or negative.shape!=prior.shape:raise ValueError("unaligned inputs")
    if not (positive.any() and negative.any()) or np.any(positive&negative):raise ValueError("invalid or overlapping strokes")
    if not 1<=iterations<=5:raise ValueError("iteration count")
    mask=np.where(prior>=128,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype(np.uint8)
    mask[positive]=cv2.GC_FGD;mask[negative]=cv2.GC_BGD
    cv2.grabCut(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),mask,None,np.zeros((1,65),np.float64),np.zeros((1,65),np.float64),iterations,cv2.GC_INIT_WITH_MASK)
    out=np.where((mask==cv2.GC_FGD)|(mask==cv2.GC_PR_FGD),255,0).astype(np.uint8)
    if not ((out[positive]==255).all() and (out[negative]==0).all()):raise ValueError("stroke changed")
    return out

def selftest():
    # Deterministic fixture tests known invariants, never presented as real AI output.
    rgb=np.zeros((96,96,3),np.uint8);rgb[:]=[22,34,59];rgb[24:72,22:74]=[220,152,42]
    truth=np.zeros((96,96),np.uint8);truth[24:72,22:74]=255
    prior=cv2.GaussianBlur(truth,(11,11),2.5)
    refined=refine_edges(rgb,prior)
    assert np.array_equal(refined[(prior<=13)|(prior>=242)],prior[(prior<=13)|(prior>=242)])
    before=np.abs(prior.astype(float)-truth).mean()
    after=np.abs(refined.astype(float)-truth).mean()
    assert after<before,(before,after)
    pos=np.zeros(prior.shape,bool);pos[40:56,40:56]=True
    neg=np.zeros(prior.shape,bool);neg[:9,:]=True;neg[:,:9]=True
    cut=guided_cut(rgb,prior,pos,neg)
    iou=((cut>0)&(truth>0)).sum()/((cut>0)|(truth>0)).sum()
    assert iou>=.98,iou
    try:guided_cut(rgb,prior,pos,pos)
    except ValueError:pass
    else:raise AssertionError("overlapping strokes accepted")
    return {"fixture_mae_before":float(before),"fixture_mae_after":float(after),"grabcut_fixture_iou":float(iou)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    tests=selftest()
    im=np.asarray(Image.open(a.input).convert("RGBA"));rgb=im[:,:,:3];alpha=im[:,:,3]
    t=time.monotonic();new=refine_edges(rgb,alpha);elapsed=time.monotonic()-t
    confident=(alpha<=13)|(alpha>=242)
    assert np.array_equal(new[confident],alpha[confident])
    assert np.max(np.abs(new.astype(int)-alpha.astype(int)))<=31
    out=np.dstack([rgb,new]);Image.fromarray(out).save(a.output)
    assert np.array_equal(np.asarray(Image.open(a.output))[:,:,:3],rgb)
    # Real mask A/B over contrasting backgrounds. No independent ground truth:
    # never infer an accuracy score from agreement with the original mask.
    orig=Image.fromarray(im);refined=Image.fromarray(out)
    orig.thumbnail((360,540));refined.thumbnail((360,540))
    sheet=Image.new("RGB",(orig.width*2,orig.height*2))
    for y,col in enumerate([(25,29,38),(235,235,235)]):
        for x,img in enumerate([orig,refined]):
            back=Image.new("RGB",img.size,col);back.paste(img,(0,0),img)
            sheet.paste(back,(x*orig.width,y*orig.height))
    sheet.save(a.output.with_suffix(".ab.png"))
    info={**tests,"real_mask":True,"real_mask_ground_truth":False,"edge_seconds":elapsed,"input_sha256":hashlib.sha256(a.input.read_bytes()).hexdigest(),"changed_pixels":int((new!=alpha).sum()),"confident_pixels_preserved":True,"max_alpha_change":int(np.max(np.abs(new.astype(int)-alpha.astype(int)))),"foreground_before":float((alpha>=128).mean()),"foreground_after":float((new>=128).mean()),"semantic_parts":False}
    a.output.with_suffix(".json").write_text(json.dumps(info,indent=2));print(json.dumps(info),flush=True)
if __name__=="__main__":main()
