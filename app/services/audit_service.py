"""Local security request audit. No passwords, tokens, bodies or query strings."""
from flask import g, request, current_app
from app.models.user import identity_db
from app.services.authentication_service import now

MAX_EVENTS=50000

def init_audit():
    with identity_db(True) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS security_events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, happened_at INTEGER NOT NULL, actor_id INTEGER,
          ip TEXT NOT NULL, endpoint TEXT NOT NULL, method TEXT NOT NULL, status INTEGER NOT NULL,
          target_id INTEGER)''')

def record(endpoint, method, status, ip, actor_id=None, target_id=None):
    with identity_db(True) as con:
        con.execute('INSERT INTO security_events(happened_at,actor_id,ip,endpoint,method,status,target_id) VALUES(?,?,?,?,?,?,?)',
                    (now(),actor_id,ip[:64],endpoint[:100],method[:12],int(status),target_id))
        # Bound disk use. Institutional retention and archival policy remain PS80/87.
        if con.execute('SELECT last_insert_rowid()').fetchone()[0] % 100 == 0:
            con.execute('DELETE FROM security_events WHERE id <= (SELECT max(id) FROM security_events)-?',(MAX_EVENTS,))

def events():
    with identity_db() as con:
        return [dict(r) for r in con.execute('SELECT * FROM security_events ORDER BY id DESC LIMIT 200')]

def install_audit(app):
    from app.routes.desktop_audit import bp
    with app.app_context(): init_audit()
    app.register_blueprint(bp)
    @app.after_request
    def audit_request(response):
        endpoint=request.endpoint or 'unknown'
        if endpoint=='static' or request.method=='OPTIONS': return response
        user=getattr(g,'desktop_user',None)
        args=request.view_args or {}
        target=getattr(g,'desktop_target_id',None) or next((args[k] for k in ('study_id','user_id','invitation_id') if isinstance(args.get(k),int)),None)
        try:
            record(endpoint,request.method,response.status_code,request.remote_addr or '',user['id'] if user else getattr(g,'desktop_login_actor',None),target)
        except Exception:
            # Request may already have committed; report degraded audit, never claim rollback.
            current_app.logger.error('Desktop audit write failed; check protected storage')
            response.headers['X-IPPLIAP-Audit']='degraded'
        return response
