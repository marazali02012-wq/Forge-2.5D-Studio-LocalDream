"use strict";
const job=document.querySelector("#job"), photo=document.querySelector("#photo"), preview=document.querySelector("#preview"), statusText=document.querySelector("#status"), button=job.querySelector("button");
const token=document.querySelector("main").dataset.token;
const queued=document.querySelector("main").dataset.mode==="queue";
if(queued)button.textContent="Kuyruğa ekle ve GLB indir";
async function checked(response){
 if(!response.ok)throw Error((await response.json()).error);
 return response;
}
async function awaitJob(id){
 const headers={"X-Forge-Token":token},path="/jobs/"+id;
 statusText.textContent="Üretim sırası bekleniyor…";
 while(true){
  await new Promise(resolve=>setTimeout(resolve,1200));
  const {state}=await (await checked(await fetch(path,{headers}))).json();
  if(state==="failed")throw Error("Model üretilemedi. Görseli ve yerel kurulumu kontrol et.");
  if(state==="done")return checked(await fetch(path+"/download",{headers}));
  if(state==="running")statusText.textContent="Bu bilgisayarda 3D model üretiliyor…";
 }
}
let imageUrl;
photo.addEventListener("change", () => {
 if(imageUrl)URL.revokeObjectURL(imageUrl);
 preview.hidden=!photo.files.length;
 if(photo.files.length){imageUrl=URL.createObjectURL(photo.files[0]);preview.src=imageUrl}
 statusText.textContent="Hazır.";
});
job.addEventListener("submit",async event=>{
 event.preventDefault();const file=photo.files[0];if(!file)return;
 if(!["image/jpeg","image/png","image/webp"].includes(file.type)||file.size>20*1024*1024){statusText.textContent="PNG, JPEG veya WebP seç. En fazla 20 MiB.";return}
 button.disabled=true;photo.disabled=true;statusText.textContent="Bu bilgisayarda 3D model üretiliyor…";
 try{
  let response=await fetch(queued?"/jobs":"/generate",{method:"POST",headers:{"Content-Type":file.type,"X-Forge-Token":token},body:file});
  await checked(response);
  if(queued)response=await awaitJob((await response.json()).id);
  const url=URL.createObjectURL(await response.blob());
  const link=document.createElement("a");link.href=url;link.download="Forge-model.glb";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
  statusText.textContent="GLB indirildi. Aygıt: "+response.headers.get("X-Forge-Backend")+".";
 }catch(e){statusText.textContent=e.message}
 finally{button.disabled=false;photo.disabled=false}
});
