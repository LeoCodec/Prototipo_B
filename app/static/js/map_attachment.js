(() => {
 const zone=document.getElementById("mapAttachment"); if(!zone)return;
 const input=document.getElementById("mapFile"), img=document.getElementById("mapAttachmentPreview"), status=document.getElementById("mapAttachmentStatus"), del=document.getElementById("mapAttachmentDelete"), url=zone.dataset.url;
 let busy=false;
 const headers={"X-Requested-With":"XMLHttpRequest"};
 function refresh(){img.src=url+"?v="+Date.now();}
 img.onload=()=>{img.hidden=false;del.hidden=false;}; img.onerror=()=>{img.hidden=true;del.hidden=true;};
 refresh();
 async function upload(file){
   if(!file||busy)return;
   if(file.size>5*1024*1024){status.textContent="La imagen supera 5 MB.";return;}
   busy=true;input.disabled=true;del.disabled=true;status.textContent="Guardando captura...";
   try{const data=new FormData();data.append("image",file);const r=await fetch(url,{method:"POST",headers,body:data});const j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||"No se pudo guardar.");refresh();status.textContent="Captura guardada.";}
   catch(e){status.textContent=e.message||"Error de conexión.";}
   finally{busy=false;input.disabled=false;del.disabled=false;input.value="";}
 }
 input.addEventListener("change",e=>{e.stopPropagation();upload(input.files[0]);});
 zone.addEventListener("click",e=>{if(e.target===zone)zone.focus();});
 zone.addEventListener("dragover",e=>e.preventDefault());
 zone.addEventListener("drop",e=>{e.preventDefault();upload(e.dataTransfer.files[0]);});
 zone.addEventListener("paste",e=>{const item=[...e.clipboardData.items].find(x=>x.type.startsWith("image/"));if(item){e.preventDefault();upload(item.getAsFile());}});
 del.addEventListener("click",async()=>{if(busy||!confirm("¿Eliminar esta captura?"))return;busy=true;input.disabled=true;del.disabled=true;try{const r=await fetch(url,{method:"DELETE",headers});if(!r.ok)throw Error();img.hidden=true;img.removeAttribute("src");del.hidden=true;status.textContent="Captura eliminada.";}catch{status.textContent="No se pudo eliminar la captura.";}finally{busy=false;input.disabled=false;del.disabled=false;}});
})();
