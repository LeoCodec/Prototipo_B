(() => {
  "use strict";

  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  function createRecognition({ continuous = true, onText, onEnd, onError }) {
    if (!Recognition) return null;
    const recognition = new Recognition();
    recognition.lang = "es-MX";
    recognition.continuous = continuous;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    let finalText = "";

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += transcript.trim() + " ";
        else interim += transcript;
      }
      onText(finalText.trim(), interim.trim());
    };

    recognition.onend = () => onEnd && onEnd(finalText.trim());
    recognition.onerror = (event) => onError && onError(event.error || "speech-error");
    return recognition;
  }

  const caseButton = document.getElementById("caseVoiceStart");
  if (caseButton) {
    const input = document.querySelector('input[name="student_name"]');
    const status = document.getElementById("caseVoiceStatus");

    if (!Recognition) {
      caseButton.disabled = true;
      if (status) status.textContent = "Dictado no disponible en este navegador.";
    } else {
      caseButton.addEventListener("click", () => {
        caseButton.disabled = true;
        status.textContent = "Escuchando nombre...";

        const rec = createRecognition({
          continuous: false,
          onText: (finalText, interim) => input.value = (finalText || interim).trim(),
          onEnd: (text) => {
            if (text) input.value = text;
            caseButton.disabled = false;
            status.textContent = text
              ? "Nombre transcrito. Puede corregirlo antes de crear."
              : "No se detectó voz.";
          },
          onError: () => {
            caseButton.disabled = false;
            status.textContent = "No se pudo usar el micrófono.";
          },
        });

        try { rec.start(); }
        catch (_) {
          caseButton.disabled = false;
          status.textContent = "El micrófono ya está activo o no tiene permiso.";
        }
      });
    }
  }

  const form = document.getElementById("studyForm");
  if (!form) return;

  const fields = [
    "predial_anual","gastos_anuales","vacaciones_anual","renta","luz","agua",
    "telefono_gasto","gas","alimentos","automovil","pasajes","colegiaturas",
    "vestido","medico_medicinas","muebles_hogar","creditos_personales","otros_gastos"
  ];

  const annualDefaults = new Set(["predial_anual","gastos_anuales","vacaciones_anual"]);
  const periodOptions = [
    ["mensual","Mensual"],["bimestral","Bimestral"],["trimestral","Trimestral"],
    ["cuatrimestral","Cuatrimestral"],["semestral","Semestral"],["anual","Anual"]
  ];

  fields.forEach((name) => {
    const input = form.elements.namedItem(name);
    if (!input || form.elements.namedItem(name + "_periodo")) return;

    const select = document.createElement("select");
    select.name = name + "_periodo";
    select.className = "period-select";
    periodOptions.forEach(([value,label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    });

    const saved =
      (typeof initial !== "undefined" && initial.data && initial.data[name + "_periodo"])
      || (annualDefaults.has(name) ? "anual" : "mensual");

    select.value = saved;
    input.insertAdjacentElement("afterend", select);
  });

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

  if (!Recognition) {
    startButton.disabled = true;
    stopButton.disabled = true;
    status.textContent = "Este navegador no ofrece reconocimiento de voz. El formulario manual sigue disponible.";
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

  function applyResult(result) {
    Object.entries(result.data || {}).forEach(([name, value]) => {
      if (name !== "dictado_original") setField(name, value);
    });

    (result.family_members || []).forEach((member) => {
      if (typeof addFamily === "function") addFamily(member);
    });

    (result.income_rows || []).forEach((income) => {
      if (typeof addIncome === "function") addIncome(income);
    });

    (result.extra_expenses || []).forEach((item) => {
      if (typeof addExtraExpense === "function") addExtraExpense(item);
    });

    if (typeof updateFamilyMeta === "function") updateFamilyMeta();
    if (typeof schedule === "function") schedule();

    detectedBox.innerHTML = (result.detected || []).length
      ? "<strong>Detectado:</strong><ul>" + result.detected.map((x) => "<li>" + x + "</li>").join("") + "</ul>"
      : "<strong>No se detectaron campos estructurados.</strong>";

    warningsBox.innerHTML = (result.warnings || []).length
      ? "<strong>Revise:</strong><ul>" + result.warnings.map((x) => "<li>" + x + "</li>").join("") + "</ul>"
      : "";

    status.textContent = "Dictado interpretado. Revise los campos antes de guardar.";
  }

  async function interpret() {
    const text = textarea.value.trim();
    if (!text) {
      status.textContent = "Primero dicte o escriba una descripción del caso.";
      return;
    }

    parseButton.disabled = true;
    status.textContent = "Interpretando dictado...";

    try {
      const response = await fetch(voiceBox.dataset.dictationUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error();
      applyResult(result);
    } catch (_) {
      status.textContent = "No se pudo interpretar el dictado. La transcripción no se perdió.";
    } finally {
      parseButton.disabled = false;
    }
  }

  startButton.addEventListener("click", () => {
    if (!Recognition) return;

    baseText = textarea.value.trim();
    startButton.disabled = true;
    stopButton.disabled = false;
    status.textContent = "Escuchando... Hable con pausas entre alumno, familia, ingresos y gastos.";

    recognition = createRecognition({
      continuous: true,
      onText: (finalText, interim) => {
        const prefix = baseText ? baseText + " " : "";
        textarea.value = prefix + finalText + (interim ? " " + interim : "");
      },
      onEnd: (finalText) => {
        const prefix = baseText ? baseText + " " : "";
        if (finalText) textarea.value = (prefix + finalText).trim();
        startButton.disabled = false;
        stopButton.disabled = true;
        status.textContent = "Dictado detenido. Puede corregir la transcripción o interpretarla.";
      },
      onError: (error) => {
        startButton.disabled = false;
        stopButton.disabled = true;
        status.textContent = "Error de micrófono: " + error;
      },
    });

    try { recognition.start(); }
    catch (_) {
      startButton.disabled = false;
      stopButton.disabled = true;
      status.textContent = "No fue posible iniciar el micrófono.";
    }
  });

  stopButton.addEventListener("click", () => recognition && recognition.stop());
  parseButton.addEventListener("click", interpret);
})();
