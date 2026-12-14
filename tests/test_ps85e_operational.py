from io import BytesIO
from urllib.parse import urlsplit
from app.extensions import db
from app.models.study import Study
from app.services.authentication_service import bootstrap,authenticate
from app.services.user_service import create_user,change_own_password
from app.services.permission_service import assign,assigned_ids
from app.services.institutional_form_service import load_form,save_form

def test_ps85e_scope(tmp_path,monkeypatch):
    from app import create_app
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    a=create_app();a.config['TESTING']=True
    pw='Frase de prueba con flores 82!';new='Frase nueva para pruebas 93!'
    with a.app_context():
        bootstrap('responsable1','Persona ficticia',pw)
        uid=create_user('alumno1','Persona ficticia','practicante',pw);change_own_password(uid,pw,new)
        token=authenticate('alumno1',new,'127.0.0.1')[0]
        first=Study(folio='TEST1',student_name='ASSIGNED_TEST',status='FORMULARIO');other=Study(folio='TEST2',student_name='SECRET_OTHER',status='FORMULARIO');db.session.add_all([first,other]);db.session.commit();sid,oid=first.id,other.id
        assign(uid,sid);save_form(a.instance_path,sid,{'data':{'final_fee':500,'colegiatura_maxima':1900}})
    c=a.test_client();headers={'Origin':'http://localhost','X-CSRF-Token':'test-csrf','X-Requested-With':'XMLHttpRequest'}
    with c.session_transaction() as sess:sess['desktop_sid']=token;sess['desktop_csrf']='test-csrf'
    assert c.get('/').status_code==200
    assert b'SECRET_OTHER' not in c.get('/estudios/').data
    assert c.get(f'/estudios/{sid}').status_code==200
    for suffix in ('','/preview','/word','/excel','/mapa-captura?slot=2'):
        assert c.get(f'/estudios/{oid}'+suffix).status_code==403
    for suffix in ('/guardar','/dictado','/cerrar','/mapa-captura?slot=2','/archivar'):
        assert c.post(f'/estudios/{oid}'+suffix,headers=headers,json={}).status_code==403
    assert c.post('/estudios/exportar/excel',headers=headers,data={'study_ids':[str(sid),str(oid)]}).status_code==403
    r=c.post(f'/estudios/{sid}/guardar',headers=headers,json={'data':{'nombre_alumno':'Ficticio','final_fee':1,'colegiatura_maxima':5}});assert r.status_code==200
    with a.app_context():
        d=load_form(a.instance_path,sid)['data'];assert d['final_fee']==500 and d['colegiatura_maxima']==1900
    assert c.get(f'/estudios/{sid}/word').status_code==200
    assert c.get(f'/estudios/{sid}/excel').status_code==200
    assert c.post('/estudios/exportar/excel',headers=headers,data={'study_ids':[str(sid)]}).status_code==200
    r=c.post('/estudios/nuevo',headers=headers,data={'student_name':'Creado por practicante'});assert r.status_code==302
    created=int(urlsplit(r.location).path.rsplit('/',1)[1])
    with a.app_context():
        assert created in assigned_ids(uid);assign(uid,sid,False)
    assert c.get(f'/estudios/{created}').status_code==200
    assert c.get(f'/estudios/{sid}').status_code==403
    assert c.get('/desktop-admin/users').status_code==403
    assert c.get('/desktop-audit/').status_code==403
    with a.app_context():db.session.remove();db.engine.dispose()
