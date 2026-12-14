from app.services.permission_service import permitted

def test_ps85b_matrix():
    assert permitted('soporte','desktop_audit.index')
    assert not permitted('responsable','desktop_audit.index')
    assert permitted('responsable','desktop_audit.summary')
    for role in ['soporte','practicante','trabajo_social']:
        assert not permitted(role,'institutional.archive','POST')
        assert not permitted(role,'institutional.restore','POST')
    for endpoint in ['institutional.form','institutional.word','institutional.excel','desktop_admin.index','desktop_permissions.assignments']:
        assert not permitted('soporte',endpoint)
    assert permitted('responsable','institutional.archive','POST')
    assert not permitted('responsable','institutional.delete','POST')

def test_ps85b_migrate_identity(tmp_path):
    from flask import Flask
    from app.models.user import SCHEMA, identity_db, init_identity
    a=Flask(__name__);a.config['IPPLIAP_DATA_ROOT']=str(tmp_path);(tmp_path/'instance').mkdir()
    with a.app_context():
        with identity_db() as c:
            c.executescript(SCHEMA.replace(", 'soporte'",'').replace(",'soporte'",''))
            c.execute("INSERT INTO users(id,username,full_name,password_hash,role,created_at) VALUES(9,'test','Test','placeholder','responsable',1)")
            c.execute("INSERT INTO sessions VALUES('test',9,1,1)")
        init_identity();init_identity()
        with identity_db() as c:
            assert c.execute('SELECT user_id FROM sessions').fetchone()[0]==9
            assert c.execute('SELECT password_hash FROM users WHERE id=9').fetchone()[0]=='placeholder'
            c.execute("INSERT INTO users(username,full_name,password_hash,role,created_at) VALUES('tec','Test','placeholder','soporte',1)")
            assert c.execute('PRAGMA foreign_key_check').fetchone() is None

def test_ps85b_real_roles_and_archive(tmp_path,monkeypatch):
    from app import create_app
    from app.extensions import db
    from app.models.study import Study
    from app.services.authentication_service import bootstrap,authenticate
    from app.services.user_service import create_user,change_own_password
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    a=create_app();a.config['TESTING']=True
    pw='Frase de prueba con flores 82!';new='Frase nueva para pruebas 93!'
    with a.app_context():
        bootstrap('responsable1','Persona ficticia',pw)
        uid=create_user('tecnico1','Soporte ficticio','soporte',pw);change_own_password(uid,pw,new)
        admin=authenticate('responsable1',pw,'127.0.0.1')[0];tech=authenticate('tecnico1',new,'127.0.0.1')[0]
        s=Study(folio='PS85B-TEST',student_name='PRIVATE_STUDENT',status='FORMULARIO');db.session.add(s);db.session.commit();sid=s.id
    c=a.test_client();base=f'/estudios/{sid}';headers={'Origin':'http://localhost','X-CSRF-Token':'test-csrf'}
    with c.session_transaction() as sess:sess['desktop_sid']=admin;sess['desktop_csrf']='test-csrf'
    assert c.get('/desktop-audit/').status_code==403
    assert c.get('/desktop-audit/summary').status_code==200
    assert c.post(base+'/archivar',headers=headers).status_code==302
    assert c.get(base).status_code==404
    assert c.get(base+'/word').status_code==404
    assert c.post(base+'/recuperar',headers=headers).status_code==302
    assert c.get(base).status_code==200
    with c.session_transaction() as sess:sess['desktop_sid']=tech
    assert c.get('/desktop-audit/').status_code==200
    assert c.get('/').status_code==302
    assert c.get(base).status_code==403
    assert c.post(base+'/archivar',headers=headers).status_code==403
    with a.app_context():db.session.remove();db.engine.dispose()
