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
    people=[u for u in users() if u['role']=='practicante' and u['active']]
    cases=Study.query.filter(Study.status!='ARCHIVADO').order_by(Study.id.desc()).all()
    return render_template('desktop_security/assignments.html',people=people,cases=cases,assigned={u['id']:assigned_ids(u['id']) for u in people})

def change(enable):
    admin_required(); require_csrf()
    try: assign(int(request.form.get('user_id','')),int(request.form.get('study_id','')),enable)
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
    ids=assigned_ids(g.desktop_user['id'])
    cases=Study.query.filter(Study.id.in_(ids),Study.status!='ARCHIVADO').all() if ids else []
    return render_template('desktop_security/my_cases.html',cases=[masked_summary(s) for s in cases])
