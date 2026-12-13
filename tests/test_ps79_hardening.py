from flask import Flask
from openpyxl import Workbook
from test_ps75_auth import app
from app.services.audit_service import init_audit, record, events
from app.services.desktop_hardening import neutralize_workbook_formulas, install_hardening

def test_ps79_formula_text():
    w=Workbook(); s=w.active; s['A1']='=1+1'; s['A2']=1600
    neutralize_workbook_formulas(w)
    assert s['A1'].data_type=='s' and s['A1'].value=='=1+1' and s['A2'].value==1600

def test_ps79_audit(app):
    with app.app_context():
        init_audit(); record('institutional.word','GET',403,'127.0.0.1',1,2)
        row=events()[0]
        assert row['status']==403 and row['target_id']==2 and row['ip']=='127.0.0.1'
        assert 'password' not in row and 'token' not in row

def test_ps79_headers():
    a=Flask(__name__); a.add_url_rule('/','index',lambda:'ok'); install_hardening(a)
    r=a.test_client().get('/')
    assert "object-src 'none'" in r.headers['Content-Security-Policy']
    assert r.headers['Cross-Origin-Resource-Policy']=='same-origin'

def test_ps79_institutional_csrf_and_upload(tmp_path,monkeypatch):
    from io import BytesIO
    from app import create_app
    from app.extensions import db
    from app.models.study import Study
    from app.services.authentication_service import bootstrap,authenticate
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    a=create_app();a.config['TESTING']=True
    with a.app_context():
        password='Frase de prueba con flores 82!'
        bootstrap('responsable1','Persona ficticia',password)
        token,status=authenticate('responsable1',password,'127.0.0.1');assert status==200
        study=Study(folio='PS79-TEST',student_name='Ficticio',status='FORMULARIO');db.session.add(study);db.session.commit();sid=study.id
    c=a.test_client()
    with c.session_transaction() as sess: sess['desktop_sid']=token;sess['desktop_csrf']='synthetic-test-token'
    base=f'/estudios/{sid}'
    assert c.post(base+'/guardar',json={},headers={'Origin':'http://localhost'}).status_code==403
    headers={'Origin':'http://localhost','X-CSRF-Token':'synthetic-test-token','X-Requested-With':'XMLHttpRequest'}
    assert c.post(base+'/guardar',json={'data':{'nombre_alumno':'Ficticio','colegiatura_maxima':1600}},headers=headers).status_code==200
    assert c.post(base+'/mapa-captura',data={'image':(BytesIO(b'not an image'),'x.jpg')},headers=headers).status_code==400
    assert c.get(base).headers['Cache-Control'].startswith('no-store')
    with a.app_context():db.session.remove();db.engine.dispose()
