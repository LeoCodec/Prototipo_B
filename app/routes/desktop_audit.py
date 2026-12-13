from datetime import datetime
from flask import Blueprint, render_template
from app.services.authentication_service import admin_required
from app.services.audit_service import events
bp=Blueprint('desktop_audit',__name__,url_prefix='/desktop-audit')

@bp.get('/')
def index():
    admin_required()
    return render_template('desktop_security/audit.html',events=events(),display_date=lambda t:datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M:%S'))
