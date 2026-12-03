"""Patch the pinned texture-preview experiment; no live deployment."""
from pathlib import Path
import hashlib,sys
source,target=map(Path,sys.argv[1:])
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="ed98fe4cd5884e785d78df61df9b347043f1a24c33ca1221077fa07819ef6cb5"
s=raw.decode()
def once(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b,1)
once('<model-viewer id="animatedModel"', '''<fieldset id="forgeTexTransform" hidden style="margin:4px 0;color:white;max-height:27vh;overflow:auto"><legend>Dokulu nesne: konum, yön ve boyut</legend>
<label>X <input id="forgeTexX" type="number" step="0.1" min="-10" max="10" value="0" style="width:4em"></label>
<label>Y <input id="forgeTexY" type="number" step="0.1" min="-10" max="10" value="0" style="width:4em"></label>
<label>Z <input id="forgeTexZ" type="number" step="0.1" min="-10" max="10" value="0" style="width:4em"></label>
<label>Yön (°) <input id="forgeTexYaw" type="number" step="1" min="-360" max="360" value="0" style="width:4em"></label>
<label>Boyut × <input id="forgeTexScale" type="number" step="0.05" min="0.25" max="4" value="1" style="width:4em"></label>
<button type="button" id="forgeTexApply">Değişikliği göster</button>
<a hidden id="forgeTexSave" download="Forge_Dokulu_Duzenlenmis.glb" style="color:white">Düzenlenmiş dokulu GLB indir</a>
</fieldset>
<model-viewer id="animatedModel"''')
once("j.nodes.some(n=>n.matrix||n.translation||n.rotation||n.scale||n.skin!==undefined)","j.nodes.some(n=>n.translation||n.rotation||n.scale||n.skin!==undefined)")
once(" const texturedForge=!!(baseTexture",''' const transformed=j.nodes.filter(n=>n.matrix!==undefined);
 if(transformed.length&&(!originalTexture||transformed.length!==1||transformed[0].mesh!==0||!forgeTexValidMatrix(transformed[0].matrix)))fail('Dönüşümlü GLB desteklenmiyor');
 const texturedForge=!!(baseTexture''')
f="function openAnimated(blob, originalTexture=false, rawTripo=false) {"
once(f,Path(__file__).with_name("transform.js").read_text()+"\n"+f)
once("  save.download=originalTexture?",'''  forgeTexDropEdit();forgeTexSource=originalTexture?{blob,rawTripo}:null;
  forgeTexForm.hidden=!originalTexture;
  rigView.style.height=originalTexture?'calc(100% - 128px)':'calc(100% - 36px)';
  for(const id of forgeTexFields)$(id).value=id==='forgeTexScale'?'1':'0';
  save.download=originalTexture?''')
once("Dokulu önizleme · Düzenlenmez. İndirme orijinal dosyayı korur.","Dokulu GLB: konum, yön ve boyut değiştirilebilir; özgün dosya ayrı indirilir.")
once("rigView.pause(); rigView.removeAttribute('src'); document.getElementById('saveRig').removeAttribute('href');","rigView.pause(); rigView.src=null; forgeTexSource=null;forgeTexDropEdit();document.getElementById('saveRig').removeAttribute('href');")
target.write_bytes(s.encode())
