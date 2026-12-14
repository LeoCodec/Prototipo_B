from __future__ import annotations
from datetime import datetime
from pathlib import Path
from functools import wraps
from threading import RLock
import shutil
import uuid
from app.services.map_attachment_service import attachment_path, save_attachment, attachment_slots
from flask import Blueprint,current_app,flash,jsonify,redirect,render_template,request,send_file,url_for,g,abort
from app.extensions import db
from app.models.study import Study
from app.services.institutional_form_service import delete_form,load_form,save_form
from app.services.institutional_export_service import build_bulk_excel,build_case_excel,build_case_word
from app.services.voice_intake_service import interpret_dictation

institutional_bp=Blueprint("institutional",__name__,url_prefix="/estudios")

# PS72B: serialize institutional writes within the single Waitress process.
# Cross-process concurrency and individual permissions are future steps.
_ps72b_write_lock = RLock()


def _ps72b_serial_write(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        with _ps72b_write_lock:
            return fn(*args, **kwargs)
    return wrapped


def _ps72b_reopen(study):
    if study.status == "CERRADO":
        study.status = "FORMULARIO"
        db.session.commit()


def _sync(study,p):
    d=p.get("data",{});c=p.get("calculation",{});parts=[d.get("nombre_alumno",""),d.get("apellido_paterno_alumno",""),d.get("apellido_materno_alumno","")];name=" ".join(str(x).strip() for x in parts if str(x or "").strip())
    if name:study.student_name=name
    if hasattr(study,"total_income"):study.total_income=float(c.get("total_income") or 0)
    if hasattr(study,"total_expenses"):study.total_expenses=float(c.get("total_expenses") or 0)
    if hasattr(study,"household_size"):study.household_size=int(c.get("household_size") or 1)
    if hasattr(study,"final_fee"):study.final_fee=c.get("final_fee")
    study.status="FORMULARIO";db.session.commit()

def _active_study(study_id):
    s=Study.query.get_or_404(study_id)
    if current_app.config.get('IPPLIAP_DESKTOP_MODE'):
        if s.status=='ARCHIVADO': abort(404)
        from app.services.permission_service import assigned_ids
        if g.desktop_user['role']=='practicante' and study_id not in assigned_ids(g.desktop_user['id']): abort(403)
    return s

@institutional_bp.get("/")
def index():
    desktop=current_app.config.get('IPPLIAP_DESKTOP_MODE')
    q=Study.query.filter(Study.status!='ARCHIVADO') if desktop else Study.query
    if desktop and g.desktop_user['role']=='practicante':
        from app.services.permission_service import assigned_ids
        q=q.filter(Study.id.in_(assigned_ids(g.desktop_user['id'])))
    archived=Study.query.filter_by(status='ARCHIVADO').order_by(Study.id.desc()).all() if desktop and g.desktop_user['role']=='responsable' else []
    return render_template("institutional_cases.html",studies=q.order_by(Study.id.desc()).all(),archived=archived)

@institutional_bp.post("/nuevo")
@_ps72b_serial_write
def new_case():
    name=(request.form.get("student_name") or "").strip() or "Nuevo estudio"
    if len(name)>180: abort(400)
    desktop=current_app.config.get('IPPLIAP_DESKTOP_MODE')
    folio="ES-"+datetime.now().strftime("%Y%m%d-%H%M%S")
    if desktop: folio+='-'+uuid.uuid4().hex[:10]
    s=Study(folio=folio,student_name=name,status="FORMULARIO")
    db.session.add(s);db.session.commit()
    if desktop:
        g.desktop_target_id=s.id
        if g.desktop_user['role']=='practicante':
            from app.services.permission_service import assign
            try: assign(g.desktop_user['id'],s.id)
            except Exception:
                # Separate DBs: a failed assignment must never grant access to other cases.
                current_app.logger.error('Automatic case assignment failed')
                flash('El expediente se creó, pero no pudo asignarse. Solicite apoyo a la responsable.','error')
                return redirect(url_for('institutional.index'))
    return redirect(url_for("institutional.form",study_id=s.id))

@institutional_bp.get("/<int:study_id>")
def form(study_id):
    s=_active_study(study_id);return render_template("institutional_form.html",study=s,payload=load_form(current_app.instance_path,study_id))

@institutional_bp.post("/<int:study_id>/guardar")
@_ps72b_serial_write
def save(study_id):
    s=_active_study(study_id);body=request.get_json(silent=True) or {}
    if current_app.config.get('IPPLIAP_DESKTOP_MODE') and g.desktop_user['role']=='practicante':
        if not isinstance(body,dict) or not isinstance(body.get('data'),dict): abort(400)
        old=load_form(current_app.instance_path,study_id).get('data',{})
        # Preserve authorized fields server-side, even if a crafted request modifies them.
        for key in ('final_fee','colegiatura_maxima'):
            if key in old: body['data'][key]=old[key]
            else: body['data'].pop(key,None)
    p=save_form(current_app.instance_path,study_id,body);_sync(s,p);return jsonify(ok=True,updated_at=p.get("updated_at"),calculation=p.get("calculation",{}),maps_url=p.get("maps_url",""),maps_static_url=p.get("maps_static_url",""))

@institutional_bp.post("/<int:study_id>/dictado")
def dictation(study_id):
    _active_study(study_id)
    body=request.get_json(silent=True) or {}
    speech=str(body.get("text") or "").strip()
    if not speech:
        return jsonify(ok=False,error="No se recibió texto."),400
    result=interpret_dictation(speech[:15000])
    return jsonify(ok=True,**result)

@institutional_bp.route("/<int:study_id>/mapa-captura", methods=["GET","POST","DELETE"])
@_ps72b_serial_write
def map_attachment(study_id):
    s=_active_study(study_id)
    raw=request.args.get('slot','1')
    if raw not in {'1','2','3'}: return jsonify(ok=False,error='Captura no válida.'),400
    path=attachment_path(current_app.instance_path,study_id,int(raw))
    if request.method=="GET":
        if not path.is_file(): return "",404
        response=send_file(path,mimetype="image/jpeg",conditional=False,max_age=0)
        response.headers["Cache-Control"]="private, no-store"
        return response
    if request.headers.get("X-Requested-With")!="XMLHttpRequest": return jsonify(ok=False,error="Solicitud no válida"),403
    if request.method=="DELETE":
        path.unlink(missing_ok=True)
        _ps72b_reopen(s)
        return jsonify(ok=True)
    try:
        save_attachment(path,request.files.get("image"))
    except ValueError as exc:
        return jsonify(ok=False,error=str(exc)),400
    _ps72b_reopen(s)
    return jsonify(ok=True)

@institutional_bp.post("/<int:study_id>/cerrar")
@_ps72b_serial_write
def close_study(study_id):
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        return jsonify(ok=False, error="Solicitud no válida."), 403
    s = _active_study(study_id)
    p = load_form(current_app.instance_path, study_id)
    if not p.get("updated_at") or not p.get("data"):
        return jsonify(ok=False, error="Guarde y calcule el formulario antes de cerrar."), 409
    if not attachment_slots(current_app.instance_path, study_id):
        return jsonify(ok=False, error="Adjunte la captura de ubicación antes de cerrar."), 409
    s.status = "CERRADO"
    db.session.commit()
    return jsonify(ok=True, status=s.status)


@institutional_bp.get("/<int:study_id>/preview")
def preview(study_id):
    s=_active_study(study_id);return render_template("institutional_preview.html",study=s,payload=load_form(current_app.instance_path,study_id),map_attached=bool(attachment_slots(current_app.instance_path,study_id)),map_slots=attachment_slots(current_app.instance_path,study_id))

@institutional_bp.get("/<int:study_id>/excel")
@_ps72b_serial_write
def excel(study_id):
    s=_active_study(study_id);f=build_case_excel(s,current_app.instance_path);return send_file(f,as_attachment=True,download_name=f"{s.folio}_{s.student_name}_estudio.xlsx".replace(" ","_"),mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@institutional_bp.get("/<int:study_id>/word")
@_ps72b_serial_write
def word(study_id):
    s=_active_study(study_id);f=build_case_word(s,current_app.instance_path);return send_file(f,as_attachment=True,download_name=f"{s.folio}_{s.student_name}_estudio.docx".replace(" ","_"),mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

@institutional_bp.post("/exportar/excel")
@_ps72b_serial_write
def bulk_excel():
    ids=[]
    for v in request.form.getlist("study_ids"):
        try:ids.append(int(v))
        except:pass
    if not ids:flash("Seleccione al menos un caso.","warning");return redirect(url_for("institutional.index"))
    q=Study.query.filter(Study.id.in_(ids))
    if current_app.config.get('IPPLIAP_DESKTOP_MODE'):
        q=q.filter(Study.status!='ARCHIVADO')
        if g.desktop_user['role']=='practicante':
            from app.services.permission_service import assigned_ids
            allowed=set(assigned_ids(g.desktop_user['id']))
            if not set(ids)<=allowed: abort(403)
            q=q.filter(Study.id.in_(allowed))
    studies=q.order_by(Study.id.asc()).all()
    if len(studies)!=len(set(ids)): abort(404)
    f=build_bulk_excel(studies,current_app.instance_path);return send_file(f,as_attachment=True,download_name="IPPLIAP_Estudios_"+datetime.now().strftime("%Y%m%d_%H%M")+".xlsx",mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@institutional_bp.post("/<int:study_id>/eliminar")
@_ps72b_serial_write
def delete(study_id):
    s=_active_study(study_id);delete_form(current_app.instance_path,study_id)
    for slot in (1,2,3): attachment_path(current_app.instance_path,study_id,slot).unlink(missing_ok=True)
    for p in (Path(current_app.instance_path)/"field_extractions"/f"study_{study_id}.json",Path(current_app.instance_path)/"analysis"/f"study_{study_id}.json"):
        if p.exists():p.unlink()
    db.session.delete(s);db.session.commit();flash("Caso eliminado.","success");return redirect(url_for("institutional.index"))


@institutional_bp.post('/<int:study_id>/archivar')
@_ps72b_serial_write
def archive(study_id):
    from app.services.authentication_service import admin_required, require_csrf
    if not current_app.config.get('IPPLIAP_DESKTOP_MODE'): abort(404)
    admin_required(); require_csrf()
    s=_active_study(study_id); s.status='ARCHIVADO'; db.session.commit()
    flash('Expediente archivado. Puede recuperarlo desde Casos.','success')
    return redirect(url_for('institutional.index'))

@institutional_bp.post('/<int:study_id>/recuperar')
@_ps72b_serial_write
def restore(study_id):
    from app.services.authentication_service import admin_required, require_csrf
    if not current_app.config.get('IPPLIAP_DESKTOP_MODE'): abort(404)
    admin_required(); require_csrf()
    s=Study.query.get_or_404(study_id)
    if s.status!='ARCHIVADO': abort(409)
    s.status='FORMULARIO';db.session.commit()
    flash('Expediente recuperado. Revise y cierre nuevamente.','success')
    return redirect(url_for('institutional.index'))
