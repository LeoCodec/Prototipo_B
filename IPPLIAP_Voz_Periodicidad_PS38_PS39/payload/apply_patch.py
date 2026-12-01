from pathlib import Path
import re

ROOT = Path(r"C:\Users\Leo\Documents\Prototipo_B")
route = ROOT / "app/routes/institutional_forms.py"
form_service = ROOT / "app/services/institutional_form_service.py"
form_template = ROOT / "app/templates/institutional_form.html"
cases_template = ROOT / "app/templates/institutional_cases.html"

for p in (route, form_service, form_template, cases_template):
    if not p.exists():
        raise SystemExit(f"Falta archivo requerido: {p}")

# ROUTE
text = route.read_text(encoding="utf-8-sig")
voice_import = "from app.services.voice_intake_service import interpret_dictation\n"
if voice_import not in text:
    anchor = "from app.services.institutional_export_service import build_bulk_excel,build_case_excel,build_case_word\n"
    if anchor not in text:
        raise SystemExit("No se encontró el import de exportación en institutional_forms.py")
    text = text.replace(anchor, anchor + voice_import, 1)

if "def dictation(study_id):" not in text:
    anchor = '@institutional_bp.get("/<int:study_id>/preview")\n'
    block = '''@institutional_bp.post("/<int:study_id>/dictado")
def dictation(study_id):
    Study.query.get_or_404(study_id)
    body=request.get_json(silent=True) or {}
    speech=str(body.get("text") or "").strip()
    if not speech:
        return jsonify(ok=False,error="No se recibió texto."),400
    result=interpret_dictation(speech[:15000])
    return jsonify(ok=True,**result)

'''
    if anchor not in text:
        raise SystemExit("No se encontró punto de inserción para dictado")
    text = text.replace(anchor, block + anchor, 1)
route.write_text(text, encoding="utf-8", newline="\n")

# FORM SERVICE: periodicidad
text = form_service.read_text(encoding="utf-8-sig")
if "PERIOD_MONTH_FACTORS" not in text:
    anchor = 'MONTHLY_EXPENSE_FIELDS=("renta","luz","agua","telefono_gasto","gas","alimentos","automovil","pasajes","colegiaturas","vestido","medico_medicinas","muebles_hogar","creditos_personales","otros_gastos")\n'
    addition = '''

PERIOD_MONTH_FACTORS={
    "mensual":1.0,
    "bimestral":1.0/2.0,
    "trimestral":1.0/3.0,
    "cuatrimestral":1.0/4.0,
    "semestral":1.0/6.0,
    "anual":1.0/12.0,
}

def _period(value,default="mensual"):
    value=str(value or "").strip().lower()
    return value if value in PERIOD_MONTH_FACTORS else default
'''
    if anchor not in text:
        raise SystemExit("No se encontró MONTHLY_EXPENSE_FIELDS")
    text = text.replace(anchor, anchor + addition, 1)

new_expenses = '''def _expenses_monthly(data,extra_expenses=None):
    total=0.0
    detail={}
    extras=[]

    for k in MONTHLY_EXPENSE_FIELDS:
        raw=max(_number(data.get(k),0.0),0.0)
        period=_period(data.get(k+"_periodo"),"mensual")
        monthly=raw*PERIOD_MONTH_FACTORS[period]
        detail[k]=monthly
        detail[k+"_capturado"]=raw
        detail[k+"_periodo"]=period
        total+=monthly

    for k in ANNUAL_EXPENSE_FIELDS:
        raw=max(_number(data.get(k),0.0),0.0)
        period=_period(data.get(k+"_periodo"),"anual")
        monthly=raw*PERIOD_MONTH_FACTORS[period]
        detail[k]=raw
        detail[k+"_capturado"]=raw
        detail[k+"_periodo"]=period
        detail[k+"_mensual_equiv"]=monthly
        total+=monthly

    for row in extra_expenses or []:
        if not isinstance(row,dict):
            continue

        concepto=str(row.get("concepto") or "").strip()
        raw=max(_number(row.get("monto_capturado",row.get("monto_mensual")),0.0),0.0)
        period=_period(row.get("periodicidad"),"mensual")
        monthly=raw*PERIOD_MONTH_FACTORS[period]
        detalle=str(row.get("detalle") or "").strip()

        if not concepto and raw<=0 and not detalle:
            continue

        extras.append({
            "concepto":concepto or "Gasto adicional",
            "monto_capturado":round(raw,2),
            "periodicidad":period,
            "monto_mensual":round(monthly,2),
            "detalle":detalle
        })
        total+=monthly

    return total,detail,extras
'''
text, n = re.subn(
    r"def _expenses_monthly\(data,extra_expenses=None\):.*?(?=\ndef _context_flags\()",
    new_expenses + "\n",
    text,
    count=1,
    flags=re.S,
)
if n != 1:
    raise SystemExit("No se pudo reemplazar _expenses_monthly")
form_service.write_text(text, encoding="utf-8", newline="\n")

# FORM TEMPLATE
text = form_template.read_text(encoding="utf-8-sig")
if 'id="voiceIntake"' not in text:
    anchor = '<form id="studyForm" autocomplete="off">\n'
    voice_html = '''<form id="studyForm" autocomplete="off">
<section class="section" id="voiceIntake" data-dictation-url="{{ url_for('institutional.dictation', study_id=study.id) }}">
<article class="review-card voice-card">
<span class="eyebrow">CAPTURA ASISTIDA POR VOZ</span>
<h2>Dictar el caso</h2>
<p>Describa el caso con sus propias palabras. Después revise la transcripción y pulse <strong>Interpretar y rellenar</strong>.</p>
<div class="voice-actions">
<button class="btn btn-primary" type="button" id="voiceStart">Dictar caso</button>
<button class="btn" type="button" id="voiceStop" disabled>Detener</button>
<button class="btn" type="button" id="voiceInterpret">Interpretar y rellenar</button>
</div>
<label class="full-label">Transcripción del dictado
<textarea id="voiceTranscript" name="dictado_original" rows="6" placeholder="Ejemplo: El alumno José López tiene 7 años. La madre Ana López es responsable y aporta 6500. Agua 450 bimestral. Renta 3000 mensual."></textarea>
</label>
<label class="voice-check"><input type="checkbox" id="voiceOverwrite"> Permitir que el dictado sobrescriba campos que ya tienen información.</label>
<p id="voiceStatus" class="muted">El micrófono se activa únicamente al presionar el botón.</p>
<div id="voiceDetected" class="voice-result"></div>
<div id="voiceWarnings" class="voice-warning"></div>
<p class="voice-privacy"><strong>Privacidad:</strong> el sistema no guarda audio. El reconocimiento depende del navegador y algunos navegadores pueden procesar el audio mediante un servicio del proveedor. Use esta función únicamente con autorización.</p>
</article>
</section>
'''
    if anchor not in text:
        raise SystemExit("No se encontró studyForm")
    text = text.replace(anchor, voice_html, 1)

text = text.replace(
    '<th>Concepto</th>\n<th>Monto mensual (MXN)</th>\n<th>Detalle / motivo</th>',
    '<th>Concepto</th>\n<th>Monto capturado (MXN)</th>\n<th>Periodicidad</th>\n<th>Detalle / motivo</th>',
)

new_extra_function = '''function addExtraExpense(r={}){
const tr=document.createElement('tr');
const period=r.periodicidad||'mensual';
tr.innerHTML=`<td><input data-k="concepto" value="${esc(r.concepto)}" placeholder="Ej. Pago de implante"></td>
<td><input data-k="monto_mensual" type="number" step="0.01" value="${esc(r.monto_capturado??r.monto_mensual)}"></td>
<td><select data-k="periodicidad">
<option value="mensual" ${period==='mensual'?'selected':''}>Mensual</option>
<option value="bimestral" ${period==='bimestral'?'selected':''}>Bimestral</option>
<option value="trimestral" ${period==='trimestral'?'selected':''}>Trimestral</option>
<option value="cuatrimestral" ${period==='cuatrimestral'?'selected':''}>Cuatrimestral</option>
<option value="semestral" ${period==='semestral'?'selected':''}>Semestral</option>
<option value="anual" ${period==='anual'?'selected':''}>Anual</option>
</select></td>
<td><input data-k="detalle" value="${esc(r.detalle)}" placeholder="Mensualidad, tratamiento, apoyo, etc."></td>
<td><button type="button" class="btn remove-row">&times;</button></td>`;
extraBody.appendChild(tr)
}'''
text, n = re.subn(
    r"function addExtraExpense\(r=\{\}\)\{.*?\n\}",
    new_extra_function,
    text,
    count=1,
    flags=re.S,
)
if n != 1:
    raise SystemExit("No se pudo actualizar addExtraExpense")

if ".voice-actions{" not in text:
    css_anchor = ".map-fields{\nmargin:12px 0\n}"
    css_block = '''.map-fields{
margin:12px 0
}
.voice-actions{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
.voice-check{display:flex;gap:9px;align-items:center;margin-top:12px;font-weight:700}
.voice-check input{width:18px;height:18px}
.voice-result,.voice-warning{margin-top:12px;padding:12px 14px;border-radius:12px}
.voice-result:empty,.voice-warning:empty{display:none}
.voice-result{background:#f3f8ea;border:1px solid #d8dfd2}
.voice-warning{background:#fff8e6;border:1px solid #ead59b}
.voice-privacy{font-size:.9rem;margin-top:14px;padding:12px;border-left:4px solid #77a836;background:#f7f9f4}
.period-select{margin-top:7px}
'''
    if css_anchor not in text:
        raise SystemExit("No se encontró ancla CSS")
    text = text.replace(css_anchor, css_block, 1)

script_tag = '<script src="{{ url_for(\'static\', filename=\'js/institutional_voice.js\') }}"></script>\n'
if script_tag not in text:
    text = text.replace("</script>\n{% endblock %}", "</script>\n" + script_tag + "{% endblock %}", 1)
form_template.write_text(text, encoding="utf-8", newline="\n")

# CASES TEMPLATE
text = cases_template.read_text(encoding="utf-8-sig")
old_form = '<form method="POST" action="{{ url_for(\'institutional.new_case\') }}" class="manual-new-form"><label>Nombre o identificador inicial<input name="student_name" placeholder="Ej. Mateo R&iacute;os" required></label><button class="btn btn-primary" type="submit">Crear formulario</button></form>'
new_form = '<form method="POST" action="{{ url_for(\'institutional.new_case\') }}" class="manual-new-form"><label>Nombre o identificador inicial<input name="student_name" placeholder="Ej. Mateo R&iacute;os" required></label><button class="btn" type="button" id="caseVoiceStart">Dictar nombre</button><button class="btn btn-primary" type="submit">Crear formulario</button></form><small id="caseVoiceStatus" class="muted">También puede escribir el nombre manualmente.</small>'
if old_form in text:
    text = text.replace(old_form, new_form, 1)
elif 'id="caseVoiceStart"' not in text:
    raise SystemExit("No se encontró el formulario de nuevo expediente")

text = text.replace(
    ".manual-new-form{display:grid;grid-template-columns:1fr auto;",
    ".manual-new-form{display:grid;grid-template-columns:1fr auto auto;",
    1,
)
if script_tag not in text:
    text = text.replace("{% endblock %}", script_tag + "{% endblock %}", 1)
cases_template.write_text(text, encoding="utf-8", newline="\n")

print("PATCH_VOZ_PERIODICIDAD_OK")
