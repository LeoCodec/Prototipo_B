from flask import Blueprint, g, render_template, request, redirect, url_for, flash, abort
from app.extensions import db
from app.models.study import Study
from app.services.authentication_service import admin_required, require_csrf
from app.services.permission_service import assign, assigned_ids, masked_summary
from app.services.user_service import users
bp=Blueprint('desktop_permissions',__name__,url_prefix='/desktop-access')

@bp.get('/assignments')
def assignments():
    admin_required()
    from app.services.authentication_service import now
    people=[u for u in users() if u['role']=='practicante' and u['active'] and (u['expires_at'] is None or u['expires_at']>now())]
    cases=Study.query.filter(Study.status!='ARCHIVADO').order_by(Study.id.desc()).all()
    return render_template('desktop_security/assignments.html',people=people,cases=cases,assigned={u['id']:assigned_ids(u['id']) for u in people})

def change(enable):
    admin_required(); require_csrf()
    try:
        from app.routes.institutional_forms import _ps72b_write_lock
        with _ps72b_write_lock:
            study_id=int(request.form.get('study_id',''))
            assign(int(request.form.get('user_id','')),study_id,enable)
            g.desktop_target_id=study_id
    except (ValueError,TypeError) as exc: flash(str(exc),'error')
    else: flash('Asignación actualizada.','success')
    return redirect(url_for('desktop_permissions.assignments'))

@bp.post('/assign',endpoint='assign')
def assign_case(): return change(True)
@bp.post('/unassign',endpoint='unassign')
def unassign_case(): return change(False)
@bp.get('/my-cases')
def my_cases():
    if g.desktop_user['role']!='practicante': abort(403)
    return redirect(url_for('institutional.index'))
