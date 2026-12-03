"use strict";
const job=document.querySelector("#job"), photo=document.querySelector("#photo"), preview=document.querySelector("#preview"), statusText=document.querySelector("#status"), button=job.querySelector("button");
const token=document.querySelector("main").dataset.token;
const queued=document.querySelector("main").dataset.mode==="queue";
const history=document.querySelector("#history"), list=document.querySelector("#history-list");
const headers={"X-Forge-Token":token};
let busy=false;
if(queued)button.textContent="Kuyruğa ekle ve GLB indir";
function lock(value){
 busy=value;button.disabled=value;photo.disabled=value;
 for(const item of list.querySelectorAll("button"))item.disabled=value;
}
function download(response,blob){
 const url=URL.createObjectURL(blob), link=document.createElement("a");
 link.href=url;link.download="Forge-model.glb";document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),60000);
 statusText.textContent="GLB indirildi. Aygıt: "+response.headers.get("X-Forge-Backend")+".";
}
async function refreshHistory(){
 const {jobs}=await (await checked(await fetch("/jobs",{headers}))).json();
 const labels={pending:"Sırada",running:"Üretiliyor",done:"Hazır",failed:"Üretilemedi"};
 const format=new Intl.DateTimeFormat("tr-TR",{dateStyle:"short",timeStyle:"medium"});
 list.replaceChildren();
 for(const item of jobs){
  const li=document.createElement("li"), description=document.createElement("span");
  li.dataset.jobId=item.id;description.textContent=format.format(item.created*1000)+" · "+labels[item.state];
  li.append(description);
  if(item.state!=="failed"){
   const action=document.createElement("button");action.type="button";action.disabled=busy;
   action.textContent=item.state==="done"?"GLB indir":"İşe dön";
   action.addEventListener("click",()=>resume(item.id));
   li.append(action);
  }
  list.append(li);
 }
 history.hidden=jobs.length===0;
}
async function resume(id){
 if(busy)return;
 lock(true);
 try{const response=await awaitJob(id);download(response,await response.blob())}
 catch(error){statusText.textContent=error.message}
 finally{lock(false);refreshHistory().catch(()=>{})}
}
async function checked(response){
 if(!response.ok)throw Error((await response.json()).error);
 return response;
}
async function awaitJob(id){
 const path="/jobs/"+id;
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
 event.preventDefault();const file=photo.files[0];if(busy||!file)return;
 if(!["image/jpeg","image/png","image/webp"].includes(file.type)||file.size>20*1024*1024){statusText.textContent="PNG, JPEG veya WebP seç. En fazla 20 MiB.";return}
 lock(true);statusText.textContent="Bu bilgisayarda 3D model üretiliyor…";
 try{
  let response=await fetch(queued?"/jobs":"/generate",{method:"POST",headers:{"Content-Type":file.type,"X-Forge-Token":token},body:file});
  await checked(response);
  if(queued)response=await awaitJob((await response.json()).id);
  download(response,await response.blob());
 }catch(e){statusText.textContent=e.message}
 finally{lock(false);if(queued)refreshHistory().catch(()=>{})}
});

if(queued)refreshHistory().catch(()=>{statusText.textContent="İş listesi açılamadı. Sayfayı yenile."});
