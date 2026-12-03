const out=document.getElementById('inc-practice-letters');let word='';
if(out){window.addEventListener('ippliap:accepted-letter',e=>{if(typeof e.detail==='string'&&/^[A-ZÑ]$/.test(e.detail)){word+=e.detail;out.textContent='Letras aceptadas: '+word;}});document.getElementById('inc-practice-clear').addEventListener('click',()=>{word='';out.textContent='Letras aceptadas: —';});}
