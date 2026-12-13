from datetime import datetime
from flask import Blueprint, g, request, render_template, redirect, url_for, flash
from app.services.authentication_service import admin_required, require_csrf
from app.services.invitation_service import issue, redeem, revoke, invitations, init_invitations
bp=Blueprint('desktop_invites',__name__,url_prefix='/desktop-invites')

def page(token=None):
    return render_template('desktop_security/invites.html',token=token,items=invitations(),display_date=lambda t:datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M'))

@bp.get('/')
def index(): admin_required(); return page()

@bp.post('/issue')
def create():
    admin_required(); require_csrf()
    try: token=issue(request.form.get('label',''),int(request.form.get('days','')),g.desktop_user['id'])
    except (ValueError,TypeError) as exc: flash(str(exc),'error'); return redirect(url_for('desktop_invites.index'))
    return page(token)

@bp.post('/<int:invitation_id>/revoke')
def cancel(invitation_id):
    admin_required(); require_csrf()
    try: revoke(invitation_id)
    except ValueError as exc: flash(str(exc),'error')
    else: flash('Invitación revocada. La cuenta vinculada, si existía, quedó desactivada.','success')
    return redirect(url_for('desktop_invites.index'))

@bp.route('/activate',methods=['GET','POST'])
def activate():
    from flask import abort
    if getattr(g,'desktop_user',None): abort(403) # sign out before creating a new identity
    error=''
    if request.method=='POST':
        require_csrf()
        try:
            if request.form.get('password')!=request.form.get('confirm'): raise ValueError('Las contraseñas no coinciden.')
            redeem(request.form.get('token',''),request.form.get('username',''),request.form.get('full_name',''),request.form.get('password',''))
        except ValueError as exc: error=str(exc)
        else: return redirect(url_for('desktop_auth.login'))
    return render_template('desktop_security/activate.html',error=error), (400 if error else 200)

def install_invitations(app):
    with app.app_context(): init_invitations()
    app.register_blueprint(bp)
