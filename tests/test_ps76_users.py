from test_ps75_auth import app, PASS
from app.services.authentication_service import bootstrap, authenticate, session_user
from app.services.user_service import create_user, update_user, reset_user, change_own_password
import pytest

def test_ps76_deactivation(app):
    with app.app_context():
        bootstrap('responsable1','Persona ficticia',PASS)
        uid=create_user('trabajo1','Prueba','trabajo_social',PASS)
        token,status=authenticate('trabajo1',PASS,'127.0.0.1')
        assert status==200 and session_user(token)['must_change']==1
        update_user(uid,'Prueba','practicante',False)
        assert session_user(token) is None
        assert authenticate('trabajo1',PASS,'127.0.0.1')[1]==401
        with pytest.raises(ValueError): update_user(1,'Responsable','practicante',False)

def test_ps76_reset(app):
    with app.app_context():
        bootstrap('responsable1','Persona ficticia',PASS)
        uid=create_user('trabajo1','Prueba','trabajo_social',PASS)
        new='Una frase totalmente distinta 93'
        reset_user(uid,new)
        change_own_password(uid,new,PASS)
        token,status=authenticate('trabajo1',PASS,'127.0.0.1')
        assert status==200 and session_user(token)['must_change']==0
