"""Offline real-mesh A/B. Measures surface roughness, not reconstruction accuracy."""
import argparse,json,time,hashlib
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image,ImageDraw

def render(m,base,yaw,size=180):
    t=np.radians(yaw);r=np.array([[np.cos(t),0,np.sin(t)],[0,1,0],[-np.sin(t),0,np.cos(t)]])
    v=m.vertices@r.T;ref=base.vertices@r.T
    center=(ref.max(0)+ref.min(0))/2;scale=(size-16)/max(np.ptp(ref[:,:2],axis=0))
    p=(v[:,:2]-center[:2])*scale;p[:,1]*=-1;p+=size/2
    normals=m.face_normals@r.T;light=np.array([.25,.5,.83]);shade=.38+.62*np.maximum(normals@light,0)
    c=np.asarray(m.visual.vertex_colors)[m.faces,:3].mean(1);c=np.clip(c*shade[:,None],0,255).astype(np.uint8)
    img=Image.new('RGB',(size,size),(30,35,43));mask=Image.new('1',(size,size));draw=ImageDraw.Draw(img);md=ImageDraw.Draw(mask)
    for i in np.argsort(v[m.faces,2].mean(1)):
        poly=[tuple(x) for x in p[m.faces[i]]];draw.polygon(poly,fill=tuple(c[i]));md.polygon(poly,fill=1)
    return img,np.array(mask,dtype=bool)

def metric(m,b):
    diag=np.linalg.norm(b.extents);dot=(b.face_normals*m.face_normals).sum(1);w=b.face_adjacency_edges;length=np.linalg.norm(b.vertices[w[:,0]]-b.vertices[w[:,1]],axis=1)
    rough=lambda x:float(np.average(x.face_adjacency_angles,weights=length))*180/np.pi
    return dict(rough_before=rough(b),rough_after=rough(m),max_displacement=float(np.linalg.norm(m.vertices-b.vertices,axis=1).max()/diag),volume_change=float(abs(m.volume-b.volume)/max(abs(b.volume),1e-12)),flipped_faces=int((dot<0).sum()),degenerate_faces=int((m.area_faces<1e-12).sum()),same_faces=bool(np.array_equal(m.faces,b.faces)),same_colors=bool(np.array_equal(m.visual.vertex_colors,b.visual.vertex_colors)),watertight=bool(m.is_watertight),components=len(m.split(only_watertight=False)))

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};sheets=[]
    for obj in ('chair','flamingo'):
      for profile in ('fast','quality','detail'):
        path=root/(obj+'-gradient')/(profile+'-model')/'model.glb';base=trimesh.load(path,force='mesh',process=False);key=obj+'-'+profile;report[key]={};tile=Image.new('RGB',(180*6,180*2+30),(24,28,35));draw=ImageDraw.Draw(tile);draw.text((4,4),key+'  |  base / Taubin light / Taubin medium',fill='white');basemasks=[]
        for i,yaw in enumerate((0,90,180,270)):
            img,mask=render(base,base,yaw);basemasks.append(mask)
            if i<2:tile.paste(img,(i*180,30))
        for j,method in enumerate(('taubin-light','taubin-medium'),1):
            results=[];times=[]
            for rep in range(2):
                m=base.copy();start=time.perf_counter()
                if method=='taubin-light':trimesh.smoothing.filter_taubin(m,lamb=.2,nu=.202,iterations=2)
                else:trimesh.smoothing.filter_taubin(m,lamb=.3,nu=.305,iterations=4)
                times.append(time.perf_counter()-start);results.append(m)
            m=results[0];v=metric(m,base);v['seconds']=times;v['repeat_equal']=bool(np.array_equal(m.vertices,results[1].vertices));v['base_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();ious=[]
            for i,yaw in enumerate((0,90,180,270)):
                img,mask=render(m,base,yaw);a=basemasks[i];ious.append(float((a&mask).sum()/max(1,(a|mask).sum())))
                if i<2:tile.paste(img,((j*2+i)*180,30))
            v['silhouette_min']=min(ious);v['baseline_components']=len(base.split(only_watertight=False));v['baseline_degenerate']=int((base.area_faces<1e-12).sum());v['passes_conservative_gate']=bool(v['same_faces'] and v['same_colors'] and v['repeat_equal'] and v['watertight'] and v['components']==v['baseline_components'] and v['flipped_faces']==0 and v['degenerate_faces']<=v['baseline_degenerate'] and v['max_displacement']<=.005 and v['volume_change']<=.01 and v['silhouette_min']>=.98 and v['rough_after']<v['rough_before']*.95)
            report[key][method]=v;m.export(out/(key+'-'+method+'.glb'));draw.text((j*360+5,214),f'rough {v["rough_before"]:.1f}->{v["rough_after"]:.1f}  max {v["max_displacement"]*100:.2f}%  IoU {v["silhouette_min"]:.3f}',fill='white')
        sheets.append(tile.crop((0,0,tile.width,235)))
    sheet=Image.new('RGB',(1080,235*len(sheets)))
    for i,s in enumerate(sheets):sheet.paste(s,(0,235*i))
    sheet.save(out/'views.png');(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:{n:{a:round(b,5) if isinstance(b,float) else b for a,b in v.items() if a in ('rough_before','rough_after','max_displacement','volume_change','flipped_faces','silhouette_min','passes_conservative_gate','components','baseline_components','same_colors','degenerate_faces','seconds')} for n,v in r.items()} for k,r in report.items()},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
