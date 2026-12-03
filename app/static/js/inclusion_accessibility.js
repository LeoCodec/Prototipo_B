(() => {
  'use strict';
  const root = document.documentElement, key = 'ippliap.accessibility.v1';
  const defaults = {large:false,contrast:false,motion:false};
  let settings = {...defaults};
  try { const saved=JSON.parse(localStorage.getItem(key)||'{}'); for(const k of Object.keys(defaults)) settings[k] = saved?.[k] === true; } catch (_) {}
  function apply(){ for(const k of Object.keys(defaults)) root.classList.toggle('inc-'+k,settings[k]); }
  apply();
  document.addEventListener('DOMContentLoaded', () => {
    const inputs = [...document.querySelectorAll('[data-inc-setting]')];
    const status = document.getElementById('inc-settings-status');
    function save() { apply(); try {localStorage.setItem(key,JSON.stringify(settings)); if(status)status.textContent='Preferencias guardadas en este navegador.';} catch (_) {if(status)status.textContent='Preferencias aplicadas durante esta página; almacenamiento no disponible.';} }
    for(const input of inputs){const k=input.dataset.incSetting; if(!(k in defaults))continue; input.checked=settings[k]; input.addEventListener('change',()=>{settings[k]=input.checked;save();});}
    document.getElementById('inc-reset')?.addEventListener('click',()=>{settings={...defaults};for(const input of inputs)input.checked=false;save();});
  });
})();
