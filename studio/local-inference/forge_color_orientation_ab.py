"""Independent color-aware orientation experiment, real generated GLBs only.
Input mask selects pose; reference alpha is only evaluated afterwards.
"""
import argparse,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import trimesh
from scipy.ndimage import distance_transform_edt
from forge_color_ab import pose,map_pixels,raster,render,tile

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};sheets=[]
    for obj in ('chair','flamingo'):
      d=root/(obj+'-gradient');rgb=Image.open(d/'input.png').convert('RGB');rgb.thumbnail((160,160));ref=np.asarray(Image.open(d/'truth.png').convert('L').resize(rgb.size,Image.Resampling.NEAREST))>=128;rgb=np.asarray(rgb)/255
      for profile in ('fast','quality'):
        start=time.monotonic();case=d/(profile+'-model');mesh=trimesh.load(case/'model.glb',force='mesh',process=False);v=np.asarray(mesh.vertices);f=np.asarray(mesh.faces);c=np.asarray(mesh.visual.vertex_colors)[:,:3]/255
        mask=np.asarray(Image.open(d/(('fast' if profile=='fast' else 'quality')+'.png')).getchannel('A').resize((rgb.shape[1],rgb.shape[0])))>=128;interior=distance_transform_edt(mask)>2
        current_pitch=json.loads((case/'orientation.json').read_text())['pitch'];rows=[];images={}
        for yaw in (0,180):
          for pitch in (current_pitch,):
            p=pose(v,yaw,pitch);idx,w,_=raster(p,f,map_pixels(p,mask),mask.shape);hit=idx>=0;valid=interior&hit
            iou=float((mask&hit).sum()/max(1,(mask|hit).sum()));im=render(f,c,idx,w);mae=float(np.abs(rgb[valid]-im[valid]).mean()) if valid.any() else 1.
            truth_iou=float((ref&hit).sum()/max(1,(ref|hit).sum()));row={'yaw':yaw,'pitch':pitch,'mask_iou':iou,'rgb_mae':mae,'truth_iou':truth_iou};rows.append(row);images[(yaw,pitch)]=(im,hit)
        cur=next(r for r in rows if r['yaw']==0 and r['pitch']==current_pitch);best_sil=max(r['mask_iou'] for r in rows);allowed=[r for r in rows if r['mask_iou']>=best_sil-.03];candidate=min(allowed,key=lambda r:r['rgb_mae']);
        # No pose change on fragmented geometry or when colour does not clearly discriminate.
        choose=candidate if best_sil>=.65 and candidate['rgb_mae']<=cur['rgb_mae']-.035 and candidate['mask_iou']>=cur['mask_iou']-.03 else cur
        sheet=Image.new('RGB',(rgb.shape[1]*3,rgb.shape[0]+48),(32,35,42));draw=ImageDraw.Draw(sheet);draw.text((5,3),obj+' / '+profile+'; chosen '+str(choose['yaw'])+' deg',fill='white');sheet.paste(tile(rgb,ref),(0,20))
        for i,yaw in enumerate((0,180),1):
            row=max([r for r in rows if r['yaw']==yaw],key=lambda r:r['mask_iou']);im,hit=images[(yaw,row['pitch'])];sheet.paste(tile(im,hit),(i*rgb.shape[1],20));draw.text((i*rgb.shape[1]+3,rgb.shape[0]+20),f"{yaw}d I {row['mask_iou']:.2f} C {row['rgb_mae']:.2f}",fill='white')
        sheets.append(sheet);report[obj+'-'+profile]={'current':cur,'candidate':candidate,'chosen':choose,'best_silhouette':best_sil,'seconds':time.monotonic()-start,'poses':rows}
    sheet=Image.new('RGB',(max(s.width for s in sheets),sum(s.height for s in sheets)),(32,35,42));y=0
    for s in sheets:sheet.paste(s,(0,y));y+=s.height
    sheet.save(out/'views.png');(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:{a:b for a,b in r.items() if a!='poses'} for k,r in report.items()},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
