from flask import Blueprint, g, request, render_template, redirect, url_for, session, flash
from app.services.authentication_service import admin_required, require_csrf
from app.services.user_service import users, create_user, update_user, reset_user, change_own_password

bp=Blueprint('desktop_admin',__name__,url_prefix='/desktop-admin')

@bp.get('/users')
def index():
    admin_required()
    return render_template('desktop_security/users.html',users=users())

@bp.post('/users/new')
def new_user():
    admin_required(); require_csrf()
    try: create_user(request.form.get('username',''),request.form.get('full_name',''),request.form.get('role',''),request.form.get('password',''))
    except ValueError as exc: flash(str(exc),'error')
    else: flash('Cuenta creada. Deberá cambiar la contraseña al ingresar.','success')
    return redirect(url_for('desktop_admin.index'))

@bp.post('/users/<int:user_id>/update')
def update(user_id):
    admin_required(); require_csrf()
    try: update_user(user_id,request.form.get('full_name',''),request.form.get('role',''),request.form.get('active')=='1')
    except ValueError as exc: flash(str(exc),'error')
    else: flash('Cuenta actualizada y sesiones revocadas.','success')
    return redirect(url_for('desktop_admin.index'))

@bp.post('/users/<int:user_id>/reset')
def reset(user_id):
    admin_required(); require_csrf()
    try: reset_user(user_id,request.form.get('password',''))
    except ValueError as exc: flash(str(exc),'error')
    else: flash('Contraseña temporal establecida. Las sesiones anteriores se cerraron.','success')
    return redirect(url_for('desktop_admin.index'))

@bp.route('/password',methods=['GET','POST'])
def password():
    error=''
    if request.method=='POST':
        require_csrf()
        try:
            if request.form.get('new')!=request.form.get('confirm'): raise ValueError('Las contraseñas no coinciden.')
            change_own_password(g.desktop_user['id'],request.form.get('old',''),request.form.get('new',''))
        except ValueError as exc: error=str(exc)
        else:
            session.clear(); return redirect(url_for('desktop_auth.login'))
    return render_template('desktop_security/password.html',error=error), (400 if error else 200)
