(() => {
 const $=id=>document.getElementById(id),panel=$('inc-lsm-panel');if(!panel)return;
 const draft=$('inc-lsm-draft'),status=$('inc-lsm-transfer-status');
 const target=$('voiceTranscript')||document.querySelector('input[name="student_name"]');if(!target)return;
 const isName=target.matches('input[name="student_name"]');
 if(isName){const header=panel.querySelector('h3');if(header)header.textContent='Capturar nombre mediante señas';}
 if(isName){panel.classList.add('inc-name-capture');const form=target.closest('form');if(form&&!form.contains(panel))form.after(panel);draft.hidden=true;panel.querySelector('.inc-draft-label').hidden=true;$('inc-lsm-transfer').hidden=true;}
 const edit=isName?target:draft;
 function append(t){if(edit.maxLength>0&&edit.value.length+t.length>edit.maxLength)return;edit.value+=t;edit.dispatchEvent(new Event('input',{bubbles:true}));}
 const modes=[...document.querySelectorAll('[data-inc-mode]')];
 const voiceStart=$('voiceStart')||$('caseVoiceStart'),voiceStop=$('voiceStop');
 function mode(value){
   if(value==='lsm'&&voiceStop&&!voiceStop.disabled)voiceStop.click();
   if(value!=='lsm')$('lsm-camera-stop')?.click();
   if(value==='lsm'&&isName){const label=target.labels?.[0];if(label)label.scrollIntoView({block:'nearest'});}
   panel.hidden=value!=='lsm';modes.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.incMode===value)));
   if(voiceStart)voiceStart.hidden=value==='lsm'||value==='text';if(voiceStop)voiceStop.hidden=value==='lsm'||value==='text';
   if(value==='text')target.focus();
 }
 modes.forEach(b=>b.addEventListener('click',()=>mode(b.dataset.incMode)));
 // Case name recognition may not have a separate stop button. Never start both from our controls.
 if(voiceStart&&!voiceStop)voiceStart.addEventListener('click',()=>{ $('lsm-camera-stop')?.click(); });
 window.addEventListener('ippliap:accepted-letter',e=>{if(!panel.hidden&&typeof e.detail==='string'&&/^[A-ZÑ]$/.test(e.detail)){append(e.detail);}});
 $('inc-lsm-space').addEventListener('click',()=>{append(' ');});
 $('inc-lsm-back').addEventListener('click',()=>{edit.value=Array.from(edit.value).slice(0,-1).join('');edit.dispatchEvent(new Event('input',{bubbles:true}));});
 $('inc-lsm-transfer').addEventListener('click',()=>{
   const text=draft.value.trim();if(!text){status.textContent='Primero introduce o acepta texto.';return;}
   if(target.maxLength>0&&text.length>target.maxLength){status.textContent='El texto supera el límite del campo.';return;}
   if(target.value.trim()&&target.value.trim()!==text&&!window.confirm('¿Reemplazar el texto del campo con el borrador revisado?'))return;
   target.value=text;target.dispatchEvent(new Event('input',{bubbles:true}));
   status.textContent='Texto listo. Revisa los datos antes de continuar.';
   target.focus();
 });
})();
