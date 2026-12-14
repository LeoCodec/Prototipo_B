"""Deny by default. Practicantes operate on explicitly assigned cases only."""
from flask import abort, g, redirect, request, url_for
from app.models.user import identity_db

# Explicit routes only. Legacy OCR/capture/export endpoints have not been audited.
SHARED={'main.index','institutional.index','institutional.new_case','institutional.form',
        'institutional.save','institutional.dictation','institutional.map_attachment',
        'institutional.preview','institutional.close_study','institutional.word','institutional.excel',
        'inclusion.accessibility'}
RESPONSIBLE_ONLY={'institutional.bulk_excel'}
# Hard delete is blocked even for the responsible user until retention/archive workflow exists.
AUTH={'desktop_auth.login','desktop_auth.setup','desktop_auth.logout','desktop_admin.password','static'}
ADMIN={'desktop_admin.index','desktop_admin.new_user','desktop_admin.update','desktop_admin.reset',
       'desktop_permissions.assignments','desktop_permissions.assign','desktop_permissions.unassign',
       'desktop_invites.index','desktop_invites.create','desktop_invites.cancel','desktop_audit.summary','institutional.archive','institutional.restore'}
PRACTICE={'desktop_permissions.my_cases'}

def init_assignments():
    with identity_db(True) as con:
        con.execute('CREATE TABLE IF NOT EXISTS case_assignments (user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, study_id INTEGER NOT NULL, PRIMARY KEY(user_id,study_id))')

def assign(user_id, study_id, enable=True):
    from app.extensions import db
    from app.models.study import Study
    if not db.session.get(Study,study_id) or db.session.get(Study,study_id).status=='ARCHIVADO': raise ValueError('El expediente no existe.')
    with identity_db(True) as con:
        u=con.execute('SELECT role,active,expires_at FROM users WHERE id=?',(user_id,)).fetchone()
        from app.services.authentication_service import eligible
        if not u or u['role']!='practicante' or (enable and not eligible(u)): raise ValueError('Seleccione un practicante activo.')
        if enable: con.execute('INSERT OR IGNORE INTO case_assignments VALUES(?,?)',(user_id,study_id))
        else: con.execute('DELETE FROM case_assignments WHERE user_id=? AND study_id=?',(user_id,study_id))

def assigned_ids(user_id):
    with identity_db() as con: return [r[0] for r in con.execute('SELECT study_id FROM case_assignments WHERE user_id=?',(user_id,))]

def masked_summary(study):
    # No full names, addresses, finances, health, attachments or hidden raw payload.
    return {'reference': f'Caso #{int(study.id)}', 'status': study.status if study.status in {'FORMULARIO','CERRADO'} else 'En revisión'}

def permitted(role, endpoint, method='GET'):
    if endpoint in AUTH: return True
    if role=='responsable': return endpoint in SHARED|RESPONSIBLE_ONLY|ADMIN
    if role=='soporte': return endpoint in {'desktop_audit.index','desktop_audit.summary'}
    if role=='trabajo_social': return endpoint in SHARED
    if role=='practicante': return endpoint in SHARED|PRACTICE|RESPONSIBLE_ONLY
    return False

def install_permissions(app):
    from app.routes.desktop_permissions import bp
    with app.app_context(): init_assignments()
    app.register_blueprint(bp)
    @app.before_request
    def authorization():
        user=getattr(g,'desktop_user',None)
        if not user: return None # authentication gate handles this
        endpoint=request.endpoint or ''
        if user['role']=='soporte' and endpoint=='main.index' and request.method=='GET':
            return redirect(url_for('desktop_audit.index'))
        if not permitted(user['role'],endpoint,request.method): abort(403)
        if user['role']=='practicante' and endpoint.startswith('institutional.'):
            study_id=(request.view_args or {}).get('study_id')
            if study_id is not None and study_id not in assigned_ids(user['id']): abort(403)
