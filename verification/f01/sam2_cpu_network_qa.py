"""Public upstream sample only. Real SAM2 CPU inference; not Forge acceptance."""
import hashlib
import json
import sys
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import torch
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    image_path, checkpoint, output = map(Path, sys.argv[1:4])
    output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(4)
    image = Image.open(image_path).convert("RGB")
    image.thumbnail((1024,1024))
    rgb = np.asarray(image)
    h,w = rgb.shape[:2]
    point = np.array([[w*0.5,h*0.5]],dtype=np.float32)
    start = time.monotonic()
    model = build_sam2("configs/sam2.1/sam2.1_hiera_t.yaml",str(checkpoint),device="cpu",apply_postprocessing=False)
    predictor = SAM2ImagePredictor(model)
    with torch.inference_mode():
        predictor.set_image(rgb)
        masks,scores,_ = predictor.predict(point_coords=point,point_labels=np.array([1]),multimask_output=True)
    masks = np.asarray(masks,dtype=bool)
    scores = np.asarray(scores)
    assert masks.ndim==3 and masks.shape[1:]==(h,w) and len(masks)==len(scores) and np.isfinite(scores).all()
    idx=int(scores.argmax())
    mask=masks[idx]
    area=float(mask.mean())
    assert .005<area<.98 and mask[int(point[0,1]),int(point[0,0])], "Mask empty, full or misses positive point"
    canvas=np.array(rgb,copy=True)
    canvas[mask]=(canvas[mask]*.55+np.array([0,200,100])*.45).astype(np.uint8)
    overlay=Image.fromarray(canvas)
    draw=ImageDraw.Draw(overlay)
    x,y=point[0]
    draw.ellipse((x-5,y-5,x+5,y+5),fill=(255,40,40))
    overlay.save(output/"overlay.png")
    Image.fromarray(mask.astype(np.uint8)*255).save(output/"mask.png")
    image.save(output/"input.png")
    report={"actual_inference":True,"engine":"SAM2.1 tiny","device":"cpu","torch":torch.__version__,"source_commit":"2b90b9f5ceec907a1c18123530e92e794ad901a4","input_sha256":sha(image_path),"checkpoint_sha256":sha(checkpoint),"seconds":round(time.monotonic()-start,2),"mask_fraction":area,"score":float(scores[idx]),"visual_acceptance":"pending_review","forge_production_acceptance":False}
    (output/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
