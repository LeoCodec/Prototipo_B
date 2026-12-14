(() => {
 const zone=document.getElementById('mapAttachment');if(!zone)return;
 for(const slot of zone.querySelectorAll('.ip-map-slot')){
 const input=slot.querySelector('input[type=file]'),img=slot.querySelector('.ip-map-preview'),status=slot.querySelector('.ip-map-status'),del=slot.querySelector('.ip-map-delete'),url=slot.dataset.url;
 let busy=false;const headers={'X-Requested-With':'XMLHttpRequest'};
 function refresh(){img.src=url+(url.includes('?')?'&':'?')+'v='+Date.now()}
 img.onload=()=>{img.hidden=false;del.hidden=false};img.onerror=()=>{img.hidden=true;del.hidden=true};refresh();
 function lock(on){busy=on;input.disabled=on;del.disabled=on;}
 async function upload(file){if(!file||busy)return;if(file.size>5*1024*1024){status.textContent='La imagen supera 5 MB.';return}lock(true);status.textContent='Guardando captura...';try{const data=new FormData();data.append('image',file);const r=await fetch(url,{method:'POST',headers,body:data});const j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||'No se pudo guardar.');refresh();status.textContent='Captura guardada. Si el expediente estaba cerrado, deberá cerrarse de nuevo.';}catch(e){status.textContent=e.message||'Error de conexión.'}finally{lock(false);input.value=''}}
 input.addEventListener('change',e=>{e.stopPropagation();upload(input.files[0])});slot.addEventListener('click',e=>{if(!e.target.closest('input,button,a'))slot.focus()});slot.addEventListener('dragover',e=>e.preventDefault());slot.addEventListener('drop',e=>{e.preventDefault();upload(e.dataTransfer.files[0])});slot.addEventListener('paste',e=>{const item=[...e.clipboardData.items].find(x=>x.type.startsWith('image/'));if(item){e.preventDefault();upload(item.getAsFile())}});
 del.addEventListener('click',async()=>{if(busy||!confirm('¿Eliminar esta captura?'))return;lock(true);try{const r=await fetch(url,{method:'DELETE',headers});if(!r.ok)throw Error();img.hidden=true;img.removeAttribute('src');del.hidden=true;status.textContent='Captura eliminada.'}catch{status.textContent='No se pudo eliminar la captura.'}finally{lock(false)}});
 }
})();
