import {starter} from './lsm_starter_web.js';
import {vector,rank,decode,Gate} from './lsm_matcher_web.js';
const $=id=>document.getElementById(id), panel=$('inc-lsm-panel');
if(panel){
 const accept=$('inc-op-accept'), auto=$('inc-op-auto'), live=$('inc-live-letter'), status=$('inc-live-status');
 const gate=new Gate();let examples=new Map(), suggestion=null, lastAt=0, source='';
 const key='ippliap.lsm.personal.v2';
 function ready(){return [...examples.values()].filter(a=>a.length>=5).length>=2;}
 function update(label,message){suggestion=label;live.textContent=label||'—';if(status.textContent!==message)status.textContent=message;accept.disabled=!label||gate.latched;}
 function load(){try{examples=decode(localStorage.getItem(key))||new Map();}catch{examples=new Map();}}
 function reset(){gate.reset();lastAt=0;update(null,'Activa la cámara. A y B disponibles como prueba inicial.');}
 function emit(){if(panel.hidden||!suggestion||performance.now()-lastAt>500||!gate.take(suggestion))return;window.dispatchEvent(new CustomEvent('ippliap:accepted-letter',{detail:suggestion}));accept.disabled=true;status.textContent='Letra añadida. Retira la mano.';}
 accept.addEventListener('click',emit);auto.addEventListener('change',()=>{gate.latched=true;update(null,'Retira la mano para continuar.');});
 $('lsm-camera-start').addEventListener('click',()=>{load();reset();});
 window.addEventListener('ippliap:hand-stop',reset);
 window.addEventListener('ippliap:hand-frame',e=>{
  if(panel.hidden)return;const hands=e.detail||[],now=performance.now();lastAt=now;
  if(hands.length!==1){gate.step(null,now,hands.length===0);update(null,hands.length?'Para deletrear muestra una mano.':'Presenta una letra.');return;}
  const v=vector(hands[0]), personal=v?rank(examples,v):null;const guess=personal?.label||starter(hands[0]);source=personal?'personal':guess?'starter':'';const stable=gate.step(guess,now);
  update(stable,stable?(gate.latched?'Retira la mano.':(source==='starter'?'Prueba inicial: confirma la letra.':'Revisa la letra detectada.')):'Sin coincidencia clara.');
  if(stable&&source==='personal'&&auto.checked&&!gate.latched)emit();
 });
 load();reset();live.setAttribute('data-classifier-ready','true');
}
