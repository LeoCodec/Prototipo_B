from datetime import datetime
from pathlib import Path
from shutil import disk_usage
from desktop.packaging_runtime import used_bytes
from flask import Blueprint, render_template, abort, g, current_app
from app.services.audit_service import events
from app.services.authentication_service import admin_required, now
from app.models.user import identity_db
from app.services.technical_dashboard import snapshot, institutional_activity
bp=Blueprint('desktop_audit',__name__,url_prefix='/desktop-audit')

@bp.get('/')
def index():
    if not getattr(g,'desktop_user',None) or g.desktop_user['role']!='soporte': abort(403)
    return render_template('desktop_security/audit.html', **snapshot(), display_date=lambda t:datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M:%S'))

@bp.get('/summary')
def summary():
    if not getattr(g,'desktop_user',None) or g.desktop_user['role'] not in {'responsable','soporte'}: abort(403)
    with identity_db() as con:
        counts={row[0]:row[1] for row in con.execute('SELECT status,count(*) FROM security_events WHERE happened_at>=? AND status IN (401,403,429) GROUP BY status',(now()-86400,))}
    return render_template('desktop_security/summary.html',counts=counts,activity=institutional_activity(),display_date=lambda t:datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M:%S'))
