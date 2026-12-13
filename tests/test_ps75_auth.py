import pytest
from flask import Flask
from app.services.authentication_service import (install_authentication, bootstrap, authenticate, session_user, password_value)
from app.models.user import identity_db

@pytest.fixture
def app(tmp_path):
    (tmp_path/'instance').mkdir()
    a=Flask(__name__); a.config.update(TESTING=True, SECRET_KEY='test-key-only', IPPLIAP_DATA_ROOT=str(tmp_path))
    install_authentication(a)
    return a

PASS='Frase de prueba con flores 82!'

def test_ps75_bootstrap_and_revocation(app):
    with app.app_context():
        bootstrap('responsable1','Persona ficticia',PASS)
        with pytest.raises(ValueError): bootstrap('responsable2','Otra persona',PASS)
        token,status=authenticate('responsable1',PASS,'127.0.0.1')
        assert status==200 and session_user(token)['role']=='responsable'
        with identity_db(True) as con:
            assert con.execute('SELECT password_hash FROM users').fetchone()[0].startswith('$argon2id$')
            con.execute('DELETE FROM sessions')
        assert session_user(token) is None

def test_ps75_rate_limit(app):
    with app.app_context():
        bootstrap('responsable1','Persona ficticia',PASS)
        for _ in range(5): assert authenticate('responsable1','incorrecta','127.0.0.1')[1]==401
        assert authenticate('responsable1',PASS,'127.0.0.1')[1]==429

def test_ps75_weak():
    for p in ['123456789012345','adminadminadmin','responsable1 muy largo']:
        with pytest.raises(ValueError): password_value(p,'responsable1')

def test_ps75_remote_and_origin(app):
    c=app.test_client()
    assert c.get('/desktop-auth/login',environ_base={'REMOTE_ADDR':'192.168.100.23'}).status_code==403
    assert c.post('/desktop-auth/setup',headers={'Origin':'https://example.invalid'}).status_code==403
    assert c.post('/desktop-auth/setup',headers={'Origin':'http://localhost'}).status_code==403

def test_ps75_web_setup_login_logout(tmp_path, monkeypatch):
    from app import create_app
    from app.models.user import identity_db
    from app.extensions import db
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setenv('PILOT_AUTH_ENABLED','0') # desktop auth must still be mandatory
    a=create_app(); a.config['TESTING']=True
    c=a.test_client(); origin={'Origin':'http://localhost'}
    assert c.get('/').status_code==302
    assert c.get('/desktop-auth/setup').status_code==200
    with c.session_transaction() as sess: csrf=sess['desktop_csrf']
    assert c.post('/desktop-auth/setup',headers=origin,data={'csrf_token':csrf,'username':'responsable1','full_name':'Persona ficticia','password':PASS,'confirm':PASS}).status_code==302
    assert c.get('/desktop-auth/login').status_code==200
    with c.session_transaction() as sess: csrf=sess['desktop_csrf']
    assert c.post('/desktop-auth/login',headers=origin,data={'csrf_token':csrf,'username':'responsable1','password':PASS}).status_code==302
    assert c.get('/').status_code==200
    with c.session_transaction() as sess:
        assert 'desktop_sid' in sess
    # A page in the institutional UI must issue a fresh CSRF token after login.
    with c.session_transaction() as sess: csrf=sess['desktop_csrf']
    assert c.post('/desktop-auth/logout',headers=origin,data={'csrf_token':csrf}).status_code==302
    assert c.get('/').status_code==302
    with a.app_context(): db.session.remove(); db.engine.dispose()
