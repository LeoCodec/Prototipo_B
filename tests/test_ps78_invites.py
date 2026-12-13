import pytest
from test_ps75_auth import app, PASS
from app.services.authentication_service import bootstrap, authenticate, session_user
from app.services.invitation_service import issue, redeem, revoke, invitations, init_invitations
from app.models.user import identity_db

def test_ps78_single_use_and_revoke(app):
    with app.app_context():
        init_invitations(); bootstrap('responsable1','Persona ficticia',PASS)
        code=issue('Estudiante ficticio',30,1)
        uid=redeem(code,'alumno1','Estudiante ficticio',PASS)
        with pytest.raises(ValueError): redeem(code,'alumno2','Otro estudiante',PASS)
        token,status=authenticate('alumno1',PASS,'127.0.0.1')
        assert status==200 and session_user(token)['id']==uid
        revoke(invitations()[0]['id'])
        assert session_user(token) is None

def test_ps78_expiry(app):
    with app.app_context():
        init_invitations(); bootstrap('responsable1','Persona ficticia',PASS)
        code=issue('Temporal',2,1)
        with identity_db(True) as con: con.execute('UPDATE invitations SET expires_at=1')
        with pytest.raises(ValueError): redeem(code,'alumno1','Temporal',PASS)
