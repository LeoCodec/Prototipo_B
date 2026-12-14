from io import BytesIO
from pathlib import Path
from PIL import Image
import pytest
from app.services.map_attachment_service import attachment_path, attachment_slots,save_attachment
from werkzeug.datastructures import FileStorage

def test_ps85c2_slots_legacy(tmp_path):
    assert attachment_path(tmp_path,8,1)==tmp_path/'map_attachments'/'study_8.jpg'
    for slot in (1,2,3):
        stream=BytesIO();Image.new('RGB',(80,60),(slot*60,0,0)).save(stream,'PNG');stream.seek(0)
        save_attachment(attachment_path(tmp_path,8,slot),FileStorage(stream=stream,filename='sample.png'))
    assert attachment_slots(tmp_path,8)==[1,2,3]
    attachment_path(tmp_path,8,2).unlink()
    assert attachment_slots(tmp_path,8)==[1,3]
    with pytest.raises(ValueError):attachment_path(tmp_path,8,4)
    with pytest.raises(ValueError):attachment_path(tmp_path,8,'../')

def test_ps85c2_exports(tmp_path):
    from app.services.institutional_export_service import _ps85c2_excel_maps,_ps85c2_word_maps
    from openpyxl import Workbook,load_workbook
    from docx import Document
    from zipfile import ZipFile
    for slot in (1,2,3):
        path=attachment_path(tmp_path,8,slot);path.parent.mkdir(exist_ok=True);Image.new('RGB',(80,60),(slot*60,0,0)).save(path,'JPEG')
    wb=Workbook();_ps85c2_excel_maps(wb,tmp_path,8);f=tmp_path/'export.xlsx';wb.save(f)
    assert len(load_workbook(f)['Capturas ubicación']._images)==3
    doc=Document();_ps85c2_word_maps(doc,tmp_path,8);f=tmp_path/'export.docx';doc.save(f)
    with ZipFile(f) as z:assert len([n for n in z.namelist() if n.startswith('word/media/')])==3

def test_ps85c2_real_route(tmp_path,monkeypatch):
    from app import create_app
    from app.extensions import db
    from app.models.study import Study
    from app.services.authentication_service import bootstrap,authenticate
    monkeypatch.setenv('IPPLIAP_DATA_DIR',str(tmp_path/'data'))
    a=create_app();a.config['TESTING']=True
    pw='Frase de prueba con flores 82!'
    with a.app_context():
        bootstrap('responsable1','Persona ficticia',pw);token=authenticate('responsable1',pw,'127.0.0.1')[0]
        s=Study(folio='PS85C2-TEST',student_name='Ficticio',status='FORMULARIO');db.session.add(s);db.session.commit();sid=s.id
    c=a.test_client();url=f'/estudios/{sid}/mapa-captura';headers={'Origin':'http://localhost','X-CSRF-Token':'test-csrf','X-Requested-With':'XMLHttpRequest'}
    with c.session_transaction() as sess:sess['desktop_sid']=token;sess['desktop_csrf']='test-csrf'
    for slot in (1,2,3):
        stream=BytesIO();Image.new('RGB',(80,60),(slot*60,0,0)).save(stream,'PNG');stream.seek(0)
        assert c.post(url+f'?slot={slot}',data={'image':(stream,'map.png')},headers=headers).status_code==200
        assert c.get(url+f'?slot={slot}').status_code==200
    assert c.get(url+'?slot=4').status_code==400
    assert c.delete(url+'?slot=2',headers=headers).status_code==200
    assert c.get(url+'?slot=2').status_code==404
    assert c.get(url+'?slot=1').status_code==200
    assert c.get(url+'?slot=3').status_code==200
    with a.app_context():db.session.remove();db.engine.dispose()
