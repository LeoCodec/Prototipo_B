"""Desktop-only account bootstrap, Argon2id and revocable server sessions."""
import hashlib
import hmac
import ipaddress
import re
import secrets
import time
from urllib.parse import urlsplit
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from flask import (Blueprint, abort, current_app, g, redirect, render_template,
                   request, session, url_for)
from app.models.user import identity_db, init_identity

bp = Blueprint('desktop_auth', __name__, url_prefix='/desktop-auth')
# OWASP baseline: 19 MiB, two iterations, one lane. Benchmark on target PC.
HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
IDLE = 15 * 60
ABSOLUTE = 8 * 3600
WINDOW = 5 * 60
PUBLIC = {'desktop_auth.login', 'desktop_auth.setup','desktop_invites.activate'}
COMMON = {'password','passwordpassword','contraseña','contrasena','qwerty','admin','administrador','ippliap','123456789012345','letmein','1234567890','abc123','bienvenido','welcome'}

def now(): return int(time.time())
def digest(value): return hashlib.sha256(value.encode('utf-8')).hexdigest()

def username_value(value):
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,39}', value) or value in {'admin','root','administrator','administrador','ippliap','admin_prueba'}:
        raise ValueError('Elija un usuario personal de 3 a 40 caracteres, sin espacios.')
    return value

def name_value(value):
    value = value.strip()
    if not 2 <= len(value) <= 100 or any(ord(c)<32 for c in value):
        raise ValueError('Escriba un nombre válido.')
    return value

def password_value(value, username):
    low = value.casefold()
    compact = re.sub(r'[^a-z0-9]', '', low)
    if not 15 <= len(value) <= 128 or len(value.encode('utf-8')) > 512:
        raise ValueError('Use una frase de contraseña de 15 a 128 caracteres.')
    if username.casefold() in low or low in COMMON or any(compact.startswith(s) for s in ('123456','qwerty','password','contrasena','admin','ippliap')) or len(set(low)) < 5:
        raise ValueError('Evite nombres de usuario, secuencias y contraseñas comunes.')
    if any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError('No use caracteres de control.')
    return value

def verify(encoded, supplied):
    if len(supplied)>128 or len(supplied.encode('utf-8'))>512: return False
    try: return HASHER.verify(encoded, supplied)
    except (VerificationError, InvalidHashError): return False

def eligible(user, t=None):
    t = now() if t is None else t
    return bool(user and user['active'] and (user['expires_at'] is None or user['expires_at'] > t))

def has_users():
    with identity_db() as con: return bool(con.execute('SELECT 1 FROM users LIMIT 1').fetchone())

def bootstrap(username, full_name, password):
    username = username_value(username); full_name = name_value(full_name)
    encoded = HASHER.hash(password_value(password, username))
    with identity_db(True) as con:
        if con.execute('SELECT 1 FROM users LIMIT 1').fetchone(): raise ValueError('La cuenta inicial ya existe.')
        con.execute('INSERT INTO users(username,full_name,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                    (username,full_name,encoded,'responsable',now()))

def revoke_user(con, user_id): con.execute('DELETE FROM sessions WHERE user_id=?',(user_id,))

def authenticate(username, password, ip):
    """Serialize limit checks, verification and session issuance to avoid races."""
    username = username.strip().lower()[:80]
    keys = ('ip:'+digest(ip), 'user:'+digest(username))
    t=now()
    with identity_db(True) as con:
        con.execute('DELETE FROM login_limits WHERE window_start<? AND blocked_until<=?',(t-2*WINDOW,t))
        con.execute('DELETE FROM sessions WHERE last_seen<=? OR created_at<=?',(t-IDLE,t-ABSOLUTE))
        rows=[con.execute('SELECT * FROM login_limits WHERE bucket=?',(key,)).fetchone() for key in keys]
        if any(row and row['blocked_until']>t for row in rows): return None,429
        user=con.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
        ok=verify(user['password_hash'] if user else DUMMY_HASH,password)
        if not ok or not eligible(user,t):
            for key,row,threshold in zip(keys,rows,(12,5)):
                start=row['window_start'] if row and t-row['window_start']<WINDOW else t
                count=(row['failures'] if row and start==row['window_start'] else 0)+1
                con.execute('INSERT OR REPLACE INTO login_limits VALUES(?,?,?,?)',(key,count,start,t+WINDOW if count>=threshold else 0))
            return None,401
        con.execute('DELETE FROM login_limits WHERE bucket=?',(keys[1],))
        if HASHER.check_needs_rehash(user['password_hash']):
            con.execute('UPDATE users SET password_hash=? WHERE id=?',(HASHER.hash(password),user['id']))
        token=secrets.token_urlsafe(32)
        con.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(token),user['id'],t,t))
        return token,200

def session_user(token):
    if not isinstance(token,str) or not 20<=len(token)<=128: return None
    t=now()
    with identity_db(True) as con:
        row=con.execute('SELECT u.*,s.created_at AS session_created,s.last_seen FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?',(digest(token),)).fetchone()
        if not eligible(row,t) or row['session_created']<=t-ABSOLUTE or row['last_seen']<=t-IDLE:
            con.execute('DELETE FROM sessions WHERE token_hash=?',(digest(token),)); return None
        if t-row['last_seen']>=30:
            con.execute('UPDATE sessions SET last_seen=? WHERE token_hash=?',(t,digest(token)))
        # Never expose hashes to templates.
        return {k:row[k] for k in ('id','username','full_name','role','must_change','expires_at')}

def csrf_token():
    if 'desktop_csrf' not in session: session['desktop_csrf']=secrets.token_urlsafe(32)
    return session['desktop_csrf']

def require_csrf():
    expected=session.get('desktop_csrf',''); supplied=request.form.get('csrf_token','') or request.headers.get('X-CSRF-Token','')
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()): abort(403)

def loopback(value):
    try: return ipaddress.ip_address(value).is_loopback
    except (ValueError,TypeError): return False

def origin_allowed():
    if request.headers.get('Sec-Fetch-Site') in {'cross-site','same-site'}: return False
    origin=request.headers.get('Origin') or request.headers.get('Referer')
    if not origin: return False
    try:
        a,b=urlsplit(origin),urlsplit(request.host_url)
        return (a.scheme,a.hostname,a.port or (443 if a.scheme=='https' else 80))==(b.scheme,b.hostname,b.port or (443 if b.scheme=='https' else 80))
    except ValueError: return False

def admin_required():
    if not getattr(g,'desktop_user',None) or g.desktop_user['role']!='responsable': abort(403)

def screen(mode, message='', status=200, **kwargs):
    return render_template('desktop_security/auth.html',mode=mode,message=message,**kwargs),status

@bp.route('/setup',methods=['GET','POST'])
def setup():
    if has_users(): return redirect(url_for('desktop_auth.login'))
    if request.method=='POST':
        require_csrf()
        try:
            if request.form.get('password')!=request.form.get('confirm'): raise ValueError('Las contraseñas no coinciden.')
            bootstrap(request.form.get('username',''),request.form.get('full_name',''),request.form.get('password',''))
        except ValueError as exc: return screen('setup',str(exc),400)
        session.clear(); return redirect(url_for('desktop_auth.login'))
    return screen('setup')

@bp.route('/login',methods=['GET','POST'])
def login():
    if not has_users(): return redirect(url_for('desktop_auth.setup'))
    if request.method=='POST':
        require_csrf()
        token,status=authenticate(request.form.get('username',''),request.form.get('password',''),request.remote_addr or '')
        if not token: return screen('login','Espere cinco minutos e inténtelo nuevamente.' if status==429 else 'Usuario o contraseña no válidos.',status)
        old=session.get('desktop_sid')
        if old:
            with identity_db(True) as con: con.execute('DELETE FROM sessions WHERE token_hash=?',(digest(old),))
        user=session_user(token)
        g.desktop_login_actor=user['id'] if user else None
        session.clear(); session['desktop_sid']=token
        return redirect(url_for('main.index'))
    return screen('login')

@bp.post('/logout')
def logout():
    require_csrf()
    token=session.get('desktop_sid')
    if token:
        with identity_db(True) as con: con.execute('DELETE FROM sessions WHERE token_hash=?',(digest(token),))
    session.clear(); return redirect(url_for('desktop_auth.login'))

def install_authentication(app):
    with app.app_context(): init_identity()
    app.config.update(SESSION_COOKIE_NAME='ippliap_desktop_session', SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=False)
    app.register_blueprint(bp)
    app.jinja_env.globals['desktop_csrf']=csrf_token
    @app.before_request
    def desktop_gate():
        # No LAN, proxy headers or external Host names until PS82.
        try: host=urlsplit(request.host_url).hostname
        except ValueError: abort(403)
        if current_app.config.get('IPPLIAP_LAN_MODE'):
            if not request.environ.get('ippliap.trusted_lan') or not request.is_secure: abort(403)
            if request.endpoint=='desktop_auth.setup': abort(403)
        elif not loopback(request.remote_addr) or host not in {'localhost','127.0.0.1','::1'}: abort(403)
        if request.method not in {'GET','HEAD','OPTIONS'} and not origin_allowed(): abort(403)
        if request.endpoint=='static': return None
        g.desktop_user=session_user(session.get('desktop_sid'))
        if request.endpoint in PUBLIC: return None
        if not g.desktop_user:
            if request.method not in {'GET','HEAD','OPTIONS'}: abort(401)
            return redirect(url_for('desktop_auth.login'))
        if (request.endpoint or '').startswith('auth.'): abort(403)
        if g.desktop_user['must_change'] and request.endpoint not in {'desktop_admin.password','desktop_auth.logout'}:
            if request.method not in {'GET','HEAD','OPTIONS'}: abort(403)
            return redirect(url_for('desktop_admin.password'))
        return None
    @app.after_request
    def desktop_headers(response):
        response.headers['Cache-Control']='no-store, private'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        return response
