(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const letters = Array.from('ABCDEFGHIJKLMNÑOPQRSTUVWXYZ');
  let index = 0, practiced = new Set(), animation=0;
  const motion={J:'M60 12 Q60 52 36 53 Q20 51 25 31',K:'M75 35 Q64 10 37 12',Q:'M20 35 Q50 68 80 35',X:'M24 35 L76 35 L24 35',Z:'M20 14 L79 14 L20 55 L79 55'};
  const feedback=$('lsm-guided-feedback');
  function result(state,message){feedback.dataset.state=state;if(feedback.textContent!==message)feedback.textContent=message;}
  function stopMotion(){cancelAnimationFrame(animation);animation=0;}
  function showMotion(){stopMotion();const l=letters[index];$('lsm-motion').hidden=!motion[l];if(motion[l]){const path=$('lsm-motion-path');path.setAttribute('d',motion[l]);const p=path.getPointAtLength(0);$('lsm-motion-dot').setAttribute('cx',p.x);$('lsm-motion-dot').setAttribute('cy',p.y);}}
  $('lsm-motion-play').addEventListener('click',()=>{stopMotion();const path=$('lsm-motion-path'),dot=$('lsm-motion-dot'),length=path.getTotalLength();if(matchMedia('(prefers-reduced-motion: reduce)').matches||document.documentElement.classList.contains('inc-motion')){const p=path.getPointAtLength(length);dot.setAttribute('cx',p.x);dot.setAttribute('cy',p.y);return;}const start=performance.now();function frame(now){const progress=Math.min(1,(now-start)/1400),p=path.getPointAtLength(length*progress);dot.setAttribute('cx',p.x);dot.setAttribute('cy',p.y);if(progress<1)animation=requestAnimationFrame(frame);}animation=requestAnimationFrame(frame);});
  window.addEventListener('ippliap:letter-suggestion',e=>{const expected=letters[index],found=e.detail?.label;if(motion[expected]||expected==='Ñ'){result('neutral','Practica el movimiento con tu docente. Aún no se evalúa.');return;}if(!found){result('neutral','Sin coincidencia clara. Ajusta la mano.');return;}result(found===expected?'match':'different',found===expected?'Coincide con la referencia experimental.':'Se sugiere '+found+'. Intenta de nuevo.');});
  window.addEventListener('ippliap:hand-stop',()=>result('neutral','Activa la cámara para comparar.'));
  window.addEventListener('pagehide',stopMotion);
  try { const p = JSON.parse(localStorage.getItem('ippliap.lsm.practiced.v1') || '[]'); if (Array.isArray(p)) practiced = new Set(p.filter(x => letters.includes(x))); } catch (_) {}
  function draw() {
    const letter = letters[index];
    $('lsm-letter').textContent = letter;const img=$('lsm-letter-image');img.hidden=letter==='Ñ';if(letter!=='Ñ'){img.src=img.dataset.base+letter+'.webp';img.alt='Referencia de la letra '+letter;}showMotion();result('neutral','Practica la letra '+letter+'.');
    $('lsm-letter-status').textContent = `${index + 1} de ${letters.length}. ${letter === 'Ñ' ? 'Referencia pendiente de validación.' : (motion[letter]?'Observa la trayectoria.':'Imita la imagen.')}`;
    $('lsm-prev').disabled = index === 0;
    $('lsm-next').disabled = index === letters.length - 1;
    $('lsm-done').disabled = letter === 'Ñ' || practiced.has(letter);
    $('lsm-progress').textContent = `${practiced.size} letras practicadas.`;
  }
  $('lsm-prev').addEventListener('click', () => { if(index > 0) index--; draw(); });
  $('lsm-next').addEventListener('click', () => { if(index < letters.length-1) index++; draw(); });
  $('lsm-done').addEventListener('click', () => { if(letters[index] === 'Ñ') return; practiced.add(letters[index]); try { localStorage.setItem('ippliap.lsm.practiced.v1', JSON.stringify([...practiced])); } catch (_) {} draw(); });
  function nameAndIntro() {
    const raw = $('lsm-name').value.trim();
    const normalized = raw.toUpperCase().replace(/Ñ/g,'\uE000').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\uE000/g,'Ñ');
    const target = $('lsm-name-letters'); target.replaceChildren();
    for(const ch of normalized) { if (!letters.includes(ch)) continue; const span = document.createElement('span'); span.textContent=ch; target.append(span); }
    $('lsm-name-note').textContent = normalized.includes('Ñ') ? 'La Ñ requiere una referencia validada por el docente.' : 'Los acentos se omiten en este ejercicio introductorio de deletreo.';
    $('lsm-intro').textContent = `Hola, mi nombre es ${raw || '…'}. Estudio ${$('lsm-career').value} y realizo ${$('lsm-role').value} en IPPLIAP.`;
  }
  $('lsm-name').addEventListener('input', nameAndIntro);
  $('lsm-career').addEventListener('change',nameAndIntro);
  $('lsm-role').addEventListener('change',nameAndIntro);
  draw(); nameAndIntro();
})();
