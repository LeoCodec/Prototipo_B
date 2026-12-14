(() => {
  "use strict";

  const voicePolicy = document.querySelector('meta[name="ippliap-voice"]');
  const Recognition = voicePolicy && voicePolicy.content !== '1' ? null : (window.SpeechRecognition || window.webkitSpeechRecognition);

  async function ensureMicrophonePermission() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("mediaDevices-no-disponible");
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((track) => track.stop());
    return true;
  }

  function friendlyError(code) {
    const map = {
      "not-allowed": "Permiso de micrófono bloqueado. Permítalo en la configuración del sitio.",
      "service-not-allowed": "El navegador bloqueó el servicio de reconocimiento de voz.",
      "audio-capture": "No se encontró un micrófono disponible.",
      "network": "El servicio de reconocimiento de voz no pudo conectarse.",
      "no-speech": "No se detectó voz. Puede volver a hablar sin salir del formulario.",
      "aborted": "El dictado fue detenido.",
      "language-not-supported": "El reconocimiento no admite español de México en este navegador.",
      "mediaDevices-no-disponible": "Este navegador o ventana no permite acceder al micrófono.",
    };
    return map[code] || ("Error de reconocimiento: " + code);
  }

  function createRecognition({ continuous = true, onText, onStart, onEnd, onError }) {
    if (!Recognition) return null;

    const recognition = new Recognition();
    recognition.lang = "es-MX";
    recognition.continuous = continuous;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    let finalText = "";

    recognition.onstart = () => {
      finalText = "";
      if (onStart) onStart();
    };

    recognition.onresult = (event) => {
      let interim = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript || "";

        if (event.results[i].isFinal) {
          finalText += transcript.trim() + " ";
        } else {
          interim += transcript;
        }
      }

      if (onText) onText(finalText.trim(), interim.trim());
    };

    recognition.onerror = (event) => {
      if (onError) onError(event.error || "speech-error");
    };

    recognition.onend = () => {
      if (onEnd) onEnd(finalText.trim());
    };

    return recognition;
  }

  // ============================================================
  // DICTADO DEL NOMBRE AL CREAR EXPEDIENTE
  // ============================================================
  const caseButton = document.getElementById("caseVoiceStart");

  if (caseButton) {
    const input = document.querySelector('input[name="student_name"]');
    const status = document.getElementById("caseVoiceStatus");

    if (!Recognition) {
      caseButton.disabled = true;
      if (status) {
        status.textContent = "Dictado no disponible en este navegador. Puede escribir el nombre manualmente.";
      }
    } else {
      caseButton.addEventListener("click", async () => {
        let hadError = false;

        try {
          caseButton.disabled = true;
          status.textContent = "Solicitando acceso al micrófono...";
          await ensureMicrophonePermission();
        } catch (error) {
          caseButton.disabled = false;
          status.textContent = friendlyError(error.message || "not-allowed");
          return;
        }

        const rec = createRecognition({
          continuous: false,

          onStart: () => {
            status.textContent = "Escuchando nombre...";
          },

          onText: (finalText, interim) => {
            input.value = (finalText || interim).trim();
          },

          onError: (error) => {
            hadError = true;
            caseButton.disabled = false;
            status.textContent = friendlyError(error);
          },

          onEnd: (text) => {
            caseButton.disabled = false;

            if (text) input.value = text;

            if (!hadError) {
              status.textContent = text
                ? "Nombre transcrito. Puede corregirlo antes de crear."
                : "No se detectó voz. Intente nuevamente.";
            }
          },
        });

        try {
          rec.start();
        } catch (error) {
          caseButton.disabled = false;
          status.textContent = "No fue posible iniciar el reconocimiento de voz.";
        }
      });
    }
  }

  // ============================================================
  // FORMULARIO / PERIODICIDADES
  // ============================================================
  const form = document.getElementById("studyForm");
  if (!form) return;

  const expenseFields = [
    "predial_anual",
    "gastos_anuales",
    "vacaciones_anual",
    "renta",
    "luz",
    "agua",
    "telefono_gasto",
    "gas",
    "alimentos",
    "automovil",
    "pasajes",
    "colegiaturas",
    "vestido",
    "medico_medicinas",
    "muebles_hogar",
    "creditos_personales",
    "otros_gastos",
  ];

  const annualDefaults = new Set([
    "predial_anual",
    "gastos_anuales",
    "vacaciones_anual",
  ]);

  const periodOptions = [
    ["mensual", "Mensual"],
    ["bimestral", "Bimestral"],
    ["trimestral", "Trimestral"],
    ["cuatrimestral", "Cuatrimestral"],
    ["semestral", "Semestral"],
    ["anual", "Anual"],
  ];

  expenseFields.forEach((name) => {
    const input = form.elements.namedItem(name);
    if (!input || form.elements.namedItem(name + "_periodo")) return;

    const select = document.createElement("select");
    select.name = name + "_periodo";
    select.className = "period-select";

    periodOptions.forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    });

    const saved =
      (typeof initial !== "undefined" &&
        initial.data &&
        initial.data[name + "_periodo"]) ||
      (annualDefaults.has(name) ? "anual" : "mensual");

    select.value = saved;
    input.insertAdjacentElement("afterend", select);
  });

  // ============================================================
  // DICTADO COMPLETO DEL CASO
  // ============================================================
  const voiceBox = document.getElementById("voiceIntake");
  if (!voiceBox) return;

  const startButton = document.getElementById("voiceStart");
  const stopButton = document.getElementById("voiceStop");
  const parseButton = document.getElementById("voiceInterpret");
  const textarea = document.getElementById("voiceTranscript");
  const status = document.getElementById("voiceStatus");
  const detectedBox = document.getElementById("voiceDetected");
  const warningsBox = document.getElementById("voiceWarnings");
  const overwrite = document.getElementById("voiceOverwrite");

  let recognition = null;
  let baseText = "";
  let keepListening = false;
  let fatalError = false;
  let restartTimer = null;

  if (!Recognition) {
    startButton.disabled = true;
    stopButton.disabled = true;
    status.textContent =
      "Este navegador no ofrece reconocimiento de voz. El formulario manual sigue disponible.";
  }

  function setField(name, value) {
    if (value === undefined || value === null || value === "") return;

    const el = form.elements.namedItem(name);
    if (!el) return;

    if (String(el.value || "").trim() && !overwrite.checked) return;

    el.value = value;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  let pendingResult = null;
  let pendingText = "";
  const confirmButton = document.getElementById("voiceConfirm");
  function showList(target, title, items) {
    target.replaceChildren();
    if (!items.length) return;
    const heading = document.createElement("strong"); heading.textContent = title;
    const ul = document.createElement("ul");
    items.forEach(value => { const li=document.createElement("li"); li.textContent=String(value); ul.append(li); });
    target.append(heading,ul);
  }
  // PS64: revision de campos por seccion
  // PS65: identity review
  function similarIdentity(a,b) {
    const x=norm(a).split(/\s+/).filter(Boolean), y=norm(b).split(/\s+/).filter(Boolean);
    if(x.length<2||y.length<2)return false;
    const short=x.length<=y.length?x:y, long=x.length<=y.length?y:x;
    return short.length<long.length && short.every((v,i)=>v===long[i]);
  }
  function currentIdentityWarnings() {
    const issues=[];
    const names=rows(incomeBody).map(r=>r.integrante).filter(n=>norm(n));
    names.forEach((n,i)=>names.slice(i+1).forEach(m=>{
      if(norm(n)===norm(m)||similarIdentity(n,m))issues.push('Posible ingreso duplicado: '+n+' / '+m+'. Revise las filas y conserve solo las aportaciones reales.');
    }));
    const fam=rows(familyBody).filter(r=>norm(r.nombre));
    fam.forEach((r,i)=>fam.slice(i+1).forEach(t=>{
      if(norm(r.parentesco)===norm(t.parentesco)&&(norm(r.nombre)===norm(t.nombre)||similarIdentity(r.nombre,t.nombre)))issues.push('Posible integrante duplicado: '+r.nombre+' / '+t.nombre+'. Revise la tabla.');
    }));
    return issues;
  }
  // PS68: recheck only unresolved fields, using the live form after confirmation.
  let ps68ReviewState=null;
  function showManualReview(result, currentOnly=false, recheckOnly=false) {
    const groups = [
      ['Solicitud y alumno', [['solicitud_tipo','Tipo de solicitud'],['turno','Turno'],['grado','Grado o taller'],['fecha','Fecha de entrevista'],['nombre_alumno','Nombre del alumno'],['apellido_paterno_alumno','Apellido paterno'],['apellido_materno_alumno','Apellido materno'],['fecha_nacimiento','Fecha de nacimiento'],['edad','Edad'],['telefono','Teléfono'],['celular','Celular'],['calle','Calle'],['numero','Número'],['colonia','Colonia'],['codigo_postal','Código postal'],['estado','Estado'],['alcaldia_municipio','Alcaldía o municipio']]],
      ['Solicitante', [['solicitante_nombre','Nombre'],['solicitante_parentesco','Parentesco'],['solicitante_edad','Edad'],['solicitante_domicilio','Domicilio'],['solicitante_telefono','Teléfono'],['solicitante_celular','Celular'],['solicitante_escolaridad','Escolaridad'],['solicitante_ocupacion','Ocupación'],['solicitante_trabajo','Lugar de trabajo'],['solicitante_trabajo_telefono','Teléfono del trabajo'],['solicitante_correo','Correo'],['razon_apoyo','Motivo de apoyo']]],
      ['Vivienda y movilidad', [['vivienda_tenencia','Tenencia'],['vivienda_tipo','Tipo de vivienda'],['habitaciones','Habitaciones'],['dormitorios','Dormitorios'],['espacios_vivienda','Espacios'],['paredes','Paredes'],['techos','Techos'],['pisos','Pisos'],['servicios_vivienda','Servicios'],['bienes_hogar','Bienes'],['zona','Zona'],['comunidad','Comunidad'],['transporte','Transporte'],['transporte_modelo','Modelo'],['transporte_anio','Año'],['referencias','Referencias'],['maps_query','Dirección para Maps']]],
      ['Situación económica', [['total_ingresos','Total manual (alternativo a filas)'],['beca_actual_pct','Beca actual']]],
      ['Gastos familiares', [['predial_anual','Predial'],['gastos_anuales','Otros gastos anuales'],['vacaciones_anual','Vacaciones'],['renta','Renta'],['luz','Luz'],['agua','Agua'],['telefono_gasto','Teléfono / internet'],['gas','Gas'],['alimentos','Alimentos'],['automovil','Automóvil'],['pasajes','Pasajes'],['colegiaturas','Colegiaturas'],['vestido','Vestido'],['medico_medicinas','Médico y medicinas'],['muebles_hogar','Muebles'],['creditos_personales','Créditos'],['otros_gastos','Otros gastos']]],
      ['Salud y contexto', [['servicio_medico','Servicio médico'],['enfermedades_cronicas','Enfermedades crónicas'],['tiempo_libre','Tiempo libre'],['observaciones','Observaciones'],['contexto_sociofamiliar','Contexto sociofamiliar']]]
    ];
    const has=v=>v!==undefined&&v!==null&&String(v).trim()!=='';
    const actualForm=document.getElementById('studyForm');
    const field=k=>actualForm?.elements.namedItem(k);
    const actualRows=body=>[...body.querySelectorAll('tr')].map(tr=>Object.fromEntries([...tr.querySelectorAll('[data-k]')].map(el=>[el.dataset.k,el.type==='checkbox'?el.checked:el.value])));
    if (!recheckOnly) ps68ReviewState={result:result||{}, applied:currentOnly, keys:null};
    const review=ps68ReviewState;
    if(!review||!actualForm)return;
    const proposed=review.result.data||{};
    const live=review.applied;
    // PS85A: stable recheck, based on the original pending set.
    const scope=recheckOnly?review.initialKeys:null;
    const previous=review.keys?.size;
    const source=norm(review.result.data?.dictado_original||textarea.value);
    const noVehicle=/\b(?:la familia )?no (?:tiene|cuenta con) (?:automovil|auto|coche|vehiculo) propio\b/.test(source) && !/\b(?:la familia )?(?:si tiene|tiene|cuenta con) (?:automovil|auto|coche|vehiculo) propio\b/.test(source.replace(/\bno (?:tiene|cuenta con) (?:automovil|auto|coche|vehiculo) propio\b/g,''));
    const next=new Set();
    const family=actualRows(familyBody).filter(r=>has(r.nombre));
    const incomes=actualRows(incomeBody).filter(r=>has(r.integrante)&&(has(r.ingreso_mensual)||has(r.aportacion_mensual)));
    const proposedFamily=review.result.family_members||[];
    const proposedIncome=review.result.income_rows||[];
    const oldPanel=warningsBox.querySelector('[data-ps65-review]');if(oldPanel)oldPanel.remove();
    const panel=document.createElement('details');panel.dataset.ps65Review='true';panel.open=true;panel.style.marginTop='12px';
    const summary=document.createElement('summary');panel.append(summary);
    const info=document.createElement('p');info.textContent=live?'Revise los campos pendientes del formulario actual. Los datos ya completados se retiran de esta lista. Los campos opcionales pueden quedar vacíos.':'Revise la propuesta antes de confirmar. Los campos propuestos aún no se han guardado.';panel.append(info);
    function button(label,fn){const b=document.createElement('button');b.type='button';b.className='btn';b.textContent=label;b.addEventListener('click',fn);return b;}
    panel.append(button('Revisar o volver a dictar',()=>{textarea.scrollIntoView({block:'center'});textarea.focus();}));
    panel.append(button('Volver a verificar campos',()=>showManualReview(review.result,review.applied,true)));
    function add(list,id,message,target){
      if(scope&&!scope.has(id))return;
      next.add(id);const li=document.createElement('li');li.textContent=message+' ';
      if(target)li.append(button('Ir al campo',()=>{target.scrollIntoView({block:'center'});target.focus();}));
      list.append(li);
    }
    for(const [group,fields] of groups){
      const list=document.createElement('ul');
      for(const [key,label] of fields){
        if(scope&&!scope.has(key))continue;
        const el=field(key);if(!el||!('value' in el))continue;
        if(key==='total_ingresos')continue; // Alternative, checked with income-empty below.
        if(noVehicle && ['transporte_modelo','transporte_anio'].includes(key))continue;
        const v=proposed[key], filled=has(el.value)&&(!el.checkValidity||el.checkValidity());
        if(live){if(!filled)add(list,key,label+': pendiente en el formulario; complete si corresponde.',el);continue;}
        if(!has(v)){if(!filled)add(list,key,label+': sin propuesta; complete si corresponde.',el);continue;}
        const clone=el.cloneNode(true);clone.value=String(v);
        if(!has(clone.value)||(clone.checkValidity&&!clone.checkValidity()))add(list,key,label+': formato no compatible; revise.',el);
        else if(filled&&norm(el.value)!==norm(v))add(list,key,label+': propuesta distinta del valor actual; confirme o corrija.',el);
      }
      if(list.children.length){const h=document.createElement('h4');h.textContent=group;panel.append(h,list);}
    }
    const list=document.createElement('ul');
    const activeFamily=live?family:proposedFamily;
    const activeIncome=live?incomes:proposedIncome;
    if(!activeFamily.length)add(list,'family-empty','No hay integrantes; revise la tabla familiar.',familyBody.querySelector('input'));
    if(!activeIncome.length&&!has(field('total_ingresos')?.value))add(list,'income-empty','No hay ingresos registrados; confirme aportaciones o total manual.',incomeBody.querySelector('input'));
    const declared=(review.result.detected||[]).map(x=>String(x).match(/Integrantes declarados:\s*(\d+)/i)).find(Boolean);
    if(declared&&activeFamily.length!==Number(declared[1]))add(list,'family-count','Integrantes declarados: '+declared[1]+'; registrados: '+activeFamily.length+'. Revise la lista.',familyBody.querySelector('input'));
    for(const p of activeFamily){const id='family:'+norm(p.nombre)+':'+norm(p.parentesco);const missing=['nombre','parentesco','edad','ocupacion'].filter(k=>!has(p[k]));if(missing.length)add(list,id,(p.nombre||'Integrante')+': revise '+missing.join(', ')+'.',familyBody.querySelector('input'));}
    if(live)for(const p of proposedFamily){if(!family.some(x=>norm(x.nombre)===norm(p.nombre)&&norm(x.parentesco)===norm(p.parentesco)))add(list,'unapplied-family:'+norm(p.nombre),'No se encontró la fila propuesta de '+p.nombre+'; confirme manualmente.',familyBody.querySelector('input'));}
    if(live)for(const p of proposedIncome){if(!incomes.some(x=>norm(x.integrante)===norm(p.integrante)))add(list,'unapplied-income:'+norm(p.integrante),'No se encontró el ingreso propuesto de '+p.integrante+'; revise la tabla.',incomeBody.querySelector('input'));}
    if(live && typeof extraBody!=='undefined'){
      const extras=actualRows(extraBody);
      for(const p of review.result.extra_expenses||[]){
        const matching=extras.filter(x=>norm(x.concepto)===norm(p.concepto));
        if(matching.length!==1 || !has(matching[0].monto_mensual) || !Number.isFinite(Number(matching[0].monto_mensual)) || Number(matching[0].monto_mensual)<0 || !has(matching[0].periodicidad))
          add(list,'extra:'+norm(p.concepto),'Revise el importe y periodicidad de '+p.concepto+'.',extraBody.querySelector('input'));
      }
    }
    currentIdentityWarnings().forEach(message=>add(list,'identity:'+message,message,incomeBody.querySelector('input')));
    if(list.children.length){const h=document.createElement('h4');h.textContent='Integrantes e ingresos';panel.append(h,list);}
    if(!recheckOnly)review.initialKeys=new Set(next);
    review.keys=next;
    if(recheckOnly){const p=document.createElement('p');p.textContent='Verificación actualizada: '+(previous??next.size)+' → '+next.size+' pendientes. No se modificaron datos.';panel.append(p);}
    summary.textContent='Correcciones manuales y campos por revisar ('+next.size+')';
    if(!next.size){const p=document.createElement('p');p.textContent='No quedan pendientes en esta revisión. Confirme los datos y los importes antes de cerrar.';panel.append(p);}
    warningsBox.append(panel);
  }

  function previewResult(result) {
    const items = [...(result.detected || [])];
    const manualTotal=form.elements.namedItem('total_ingresos');
    if((result.income_rows||[]).length && manualTotal && String(manualTotal.value).trim())items.push('Aviso: total manual '+manualTotal.value+' MXN prevalece sobre las filas de ingresos.');
    (result.family_members || []).forEach(x=>items.push(`Integrante: ${x.nombre} / ${x.parentesco} / ${x.edad || "edad no indicada"}`));
    (result.income_rows || []).forEach(x=>items.push(`Ingreso: ${x.integrante} / ${x.ingreso_mensual === "" || x.ingreso_mensual == null ? "no indicado" : x.ingreso_mensual}; aportación: ${x.aportacion_mensual === "" || x.aportacion_mensual == null ? "no indicada" : x.aportacion_mensual}`));
    showList(detectedBox,"Propuesta (todavía no aplicada):",items.length?items:["Sin datos estructurados"]);
    showList(warningsBox,"Revise:",result.warnings || []);
    showManualReview(result);
    status.textContent="Revise la propuesta. Confirmar aplicará los datos y activará el guardado automático.";
    confirmButton.disabled=false;
  }
  function norm(value){return String(value ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g,"").trim().toLowerCase();}
  function addUnique(body, item, keys, add) {
    const candidates = [...body.querySelectorAll('tr')];
    const get = (tr,k)=>tr.querySelector(`[data-k="${k}"]`);
    const same = candidates.filter(tr=>keys.every(k=>norm(get(tr,k)?.value)===norm(item[k])));
    const report = message => { const p=document.createElement('p');p.textContent=message;warningsBox.append(p); };
    // Do not append a shorter or longer variant of an existing name.
    const nameKey=body===familyBody?'nombre':body===incomeBody?'integrante':null;
    if(nameKey && candidates.some(tr=>similarIdentity(get(tr,nameKey)?.value,item[nameKey]))){
      report('Posible identidad duplicada: '+item[nameKey]+'. Corrija la fila existente manualmente; no se agregó otra.');return false;
    }
    if(same.length>1){report('Varias filas coinciden; revise manualmente: '+keys.map(k=>item[k]).join(' / '));return false;}
    if(same.length===1){
      const tr=same[0];
      const hadAmount=String(get(tr,'monto_mensual')?.value||'').trim()!=='';
      Object.entries(item).forEach(([key,val])=>{
        if(body===extraBody && key==='periodicidad' && !overwrite.checked && hadAmount)return;
        const el=get(tr,key);
        if(!el||val===undefined||val===null||val==='')return;
        if(el.type==='checkbox'){if(val===true)el.checked=true;return;}
        if(overwrite.checked||!String(el.value).trim())el.value=val;
      });return true;
    }
    // PS63: mismo parentesco no significa misma persona.
    const roles = ['padre','madre','abuelo','abuela','hermano','hermana','tio','tia','tutor','tutora'];
    if(body===familyBody){
      const name=norm(item.nombre);
      if(!name || roles.includes(name) || candidates.some(tr=>norm(get(tr,'nombre')?.value)===name && norm(get(tr,'parentesco')?.value)!==norm(item.parentesco))){
        report('Identidad ambigua; revise manualmente: '+item.nombre);return false;
      }
    }
    if(body===incomeBody){
      const names=rows(familyBody).map(x=>norm(x.nombre));
      if(!names.includes(norm(item.integrante)) || (roles.includes(norm(item.integrante)) && candidates.some(tr=>norm(get(tr,'integrante')?.value) && norm(get(tr,'integrante')?.value)!==norm(item.integrante)))){
        report('No se pudo asociar con seguridad el ingreso a un integrante: '+item.integrante);return false;
      }
    }
    add(item); return true;
  }
  function applyResult(result) {
    const appliedAmounts = new Set();
    Object.entries(result.data || {}).forEach(([name, value]) => {
      if (name === "dictado_original") return;
      if (name.endsWith("_periodo")) {
        if (!appliedAmounts.has(name.slice(0,-8))) return;
        const el=form.elements.namedItem(name); if(el){el.value=value;el.dispatchEvent(new Event("change",{bubbles:true}));} return;
      }
      const el=form.elements.namedItem(name);
      if(el && (!String(el.value||"").trim() || overwrite.checked)) appliedAmounts.add(name);
      setField(name, value);
    });

    (result.family_members || []).forEach((member) => {
      if (typeof addFamily === "function") addUnique(familyBody, member, ["nombre","parentesco"], addFamily);
    });

    (result.income_rows || []).forEach((income) => {
      if (typeof addIncome === "function") addUnique(incomeBody, income, ["integrante"], addIncome);
    });

    (result.extra_expenses || []).forEach((item) => {
      if (typeof addExtraExpense === "function") addUnique(extraBody, item, ["concepto"], addExtraExpense);
    });

    const explicitTotal=form.elements.namedItem('total_ingresos');
    if((result.income_rows||[]).length && explicitTotal && String(explicitTotal.value).trim()){
      const msg=document.createElement('p');msg.textContent='Hay un total de ingresos manual. Tiene prioridad sobre las filas; revise si debe retirarlo.';warningsBox.append(msg);
    }
    if (typeof updateFamilyMeta === "function") updateFamilyMeta();
    if (typeof schedule === "function") schedule();

    const proposalHeading=detectedBox.querySelector('strong');
    if(proposalHeading)proposalHeading.textContent='Datos propuestos (revise los valores aplicados en el formulario):';
    const initialWarnings=warningsBox.querySelector('strong');
    if(initialWarnings)initialWarnings.textContent='Avisos de la interpretación inicial (pueden haberse resuelto):';
    showManualReview(result,true);
    status.textContent = "Datos aplicados. Revise filas, importes y avisos; los campos no detectados se conservaron.";
  }

  confirmButton.addEventListener("click", () => {
    if (!pendingResult || textarea.value.trim() !== pendingText) {
      status.textContent="La transcripción cambió. Interprete nuevamente."; confirmButton.disabled=true; return;
    }
    applyResult(pendingResult); pendingResult=null; confirmButton.disabled=true;
  });
  textarea.addEventListener("input",()=>{pendingResult=null;confirmButton.disabled=true;});

  async function interpret() {
    const text = textarea.value.trim();

    if (!text) {
      status.textContent =
        "Primero dicte o escriba una descripción del caso.";
      return;
    }

    pendingResult=null; confirmButton.disabled=true;
    parseButton.disabled = true;
    status.textContent = "Interpretando dictado...";

    try {
      const response = await fetch(voiceBox.dataset.dictationUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      const result = await response.json();

      if (!response.ok || !result.ok) {
        throw new Error(result.error || "dictation-error");
      }

      pendingResult=result; pendingText=text; previewResult(result);
    } catch (error) {
      status.textContent =
        "No se pudo interpretar el dictado. La transcripción no se perdió.";
    } finally {
      parseButton.disabled = false;
    }
  }

  function restartRecognition() {
    if (!keepListening || fatalError || !recognition) return;

    clearTimeout(restartTimer);

    restartTimer = setTimeout(() => {
      if (!keepListening || fatalError) return;

      try {
        recognition.start();
        status.textContent = "Escuchando... continúe hablando.";
      } catch (_) {
        // Si Chrome todavía no liberó la sesión, esperamos otro ciclo.
      }
    }, 350);
  }

  startButton.addEventListener("click", async () => {
    if (!Recognition) return;

    fatalError = false;
    keepListening = false;

    try {
      startButton.disabled = true;
      stopButton.disabled = false;
      status.textContent = "Solicitando acceso al micrófono...";
      await ensureMicrophonePermission();
    } catch (error) {
      startButton.disabled = false;
      stopButton.disabled = true;
      status.textContent = friendlyError(error.message || "not-allowed");
      return;
    }

    baseText = textarea.value.trim();
    keepListening = true;

    recognition = createRecognition({
      continuous: true,

      onStart: () => {
        status.textContent =
          "Escuchando... Hable normalmente. Pulse Detener cuando termine.";
      },

      onText: (finalText, interim) => {
        const prefix = baseText ? baseText + " " : "";
        textarea.value =
          prefix + finalText + (interim ? " " + interim : "");
      },

      onError: (error) => {
        const fatal = [
          "not-allowed",
          "service-not-allowed",
          "audio-capture",
          "network",
          "language-not-supported",
        ].includes(error);

        fatalError = fatal;

        if (fatal) {
          keepListening = false;
          startButton.disabled = false;
          stopButton.disabled = true;
        }

        status.textContent = friendlyError(error);
      },

      onEnd: (finalText) => {
        const prefix = baseText ? baseText + " " : "";

        if (finalText) {
          textarea.value = (prefix + finalText).trim();
        }

        if (keepListening && !fatalError) {
          baseText=textarea.value.trim();
          status.textContent =
            "La sesión de voz se reinició automáticamente. Continúe hablando.";
          restartRecognition();
          return;
        }

        startButton.disabled = false;
        stopButton.disabled = true;

        if (!fatalError) {
          status.textContent =
            "Dictado detenido. Puede corregir la transcripción o interpretarla.";
        }
      },
    });

    try {
      recognition.start();
    } catch (error) {
      keepListening = false;
      startButton.disabled = false;
      stopButton.disabled = true;
      status.textContent =
        "No fue posible iniciar el reconocimiento de voz.";
    }
  });

  stopButton.addEventListener("click", () => {
    keepListening = false;
    fatalError = false;
    clearTimeout(restartTimer);

    if (recognition) {
      try {
        recognition.stop();
      } catch (_) {}
    }

    startButton.disabled = false;
    stopButton.disabled = true;
    status.textContent =
      "Dictado detenido. Puede corregir la transcripción o interpretarla.";
  });

  parseButton.addEventListener("click", interpret);
})();
