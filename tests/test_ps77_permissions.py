from types import SimpleNamespace
from app.services.permission_service import permitted, masked_summary

def test_ps77_deny_direct_access():
    for ep in ['institutional.form','institutional.save','institutional.word','institutional.excel','institutional.bulk_excel','institutional.map_attachment','reports.excel_case','institutional.delete']:
        assert permitted('practicante',ep)==(ep in {'institutional.form','institutional.save','institutional.word','institutional.excel','institutional.bulk_excel','institutional.map_attachment'})
    assert permitted('practicante','desktop_permissions.my_cases')
    assert not permitted('trabajo_social','desktop_admin.index')
    assert not permitted('responsable','institutional.delete')
    assert not permitted('responsable','capture.mobile_capture')

def test_ps77_masking():
    data=masked_summary(SimpleNamespace(id=12,status='FORMULARIO',student_name='PRIVATE',total_income=9000))
    assert data=={'reference':'Caso #12','status':'FORMULARIO'}

def test_ps77_social():
    assert permitted('trabajo_social','institutional.save','POST')
    assert permitted('trabajo_social','institutional.word')
    assert not permitted('trabajo_social','institutional.bulk_excel','POST')

def test_ps77_real_routes(tmp_path,monkeypatch):
    from app import create_app
    from app.extensions import db
    from app.models.study import Study
    from app.services.authentication_service import bootstrap, authenticate
    from app.services.user_service import create_user,change_own_password
    from app.services.permission_service import assign
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    a=create_app(); a.config['TESTING']=True
    with a.app_context():
        password='Frase de prueba con flores 82!'; new='Frase nueva para pruebas 93!'
        bootstrap('responsable1','Persona ficticia',password)
        uid=create_user('alumno1','Persona ficticia','practicante',password)
        change_own_password(uid,password,new)
        study=Study(folio='PS77-TEST',student_name='PRIVATE_STUDENT',status='FORMULARIO')
        db.session.add(study);db.session.commit();sid=study.id
        assign(uid,sid)
        token,status=authenticate('alumno1',new,'127.0.0.1');assert status==200
    c=a.test_client()
    with c.session_transaction() as sess: sess['desktop_sid']=token
    assert b'PRIVATE_STUDENT' in c.get('/estudios/').data
    assert c.get('/desktop-access/my-cases').status_code==302
    assert c.get('/estudios/'+str(sid)).status_code==200
    with a.app_context():
        other=Study(folio='PS77-OTHER',student_name='UNASSIGNED_SECRET',status='FORMULARIO');db.session.add(other);db.session.commit();other_id=other.id
    assert b'UNASSIGNED_SECRET' not in c.get('/estudios/').data
    for suffix in ('','/word','/excel','/mapa-captura','/preview'):
        assert c.get('/estudios/'+str(other_id)+suffix).status_code==403
    assert c.get('/desktop-admin/users').status_code==403
    with a.app_context(): db.session.remove();db.engine.dispose()
