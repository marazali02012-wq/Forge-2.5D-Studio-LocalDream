{
 const by=id=>document.getElementById('f3-'+id);
 const dialog=by('panel'),state=by('state'),input=by('image'),preview=by('preview');
 let previewUrl,modelUrl, modelBuffer;
 function model(){
  if(!modelBuffer)modelBuffer=Uint8Array.from(atob('__SAMPLE_GLTF__'),c=>c.charCodeAt(0)).buffer;
  return modelBuffer;
 }
 $('quickAi').textContent='P02 · GLB dene';
 $('quickAi').setAttribute('aria-label','P02 GLB deneme ekranı');
 function show(){
  if(dialog.open)return;
  if(!modelUrl){
   modelUrl=URL.createObjectURL(new Blob([model()],{type:'model/gltf-binary'}));
   by('download-sample').href=modelUrl;
  }
  dialog.showModal();
 }
 queueMicrotask(()=>{
  $('quickAi').onclick=show;
  $('forgeAiGenerate').onclick=show;
  $('forgeRigGenerate').onclick=show;
  show();
 });
 by('close').onclick=()=>dialog.close();
 by('open-sample').onclick=()=>{
  try{
   if(showForgeAI(orientRawTripo(parseForgeAiGLB(model())))){
    dialog.close();
    msg.textContent='P02 gerçek test örneği · 14284 üçgen';
   }
  }catch(error){state.textContent='Test modeli açılamadı: '+error.message;}
 };
 function clearPreview(){
  if(previewUrl)URL.revokeObjectURL(previewUrl);
  previewUrl=undefined;preview.removeAttribute('src');preview.hidden=true;
 }
 preview.onerror=clearPreview;
 input.onchange=()=>{
  clearPreview();
  const f=input.files[0];
  if(!f)return;
  if(!['image/png','image/jpeg','image/webp'].includes(f.type)||!f.size||f.size>5*1024*1024){
   input.value='';state.textContent='PNG, JPEG veya WebP seç. En fazla 5 MB.';return;
  }
  previewUrl=URL.createObjectURL(f);preview.src=previewUrl;preview.hidden=false;
  state.textContent='Yalnız yerel önizleme. Fotoğraf gönderilmedi, yeni GLB üretilmedi.';
 };
 window.addEventListener('pagehide',()=>{clearPreview();if(modelUrl)URL.revokeObjectURL(modelUrl);});
}
