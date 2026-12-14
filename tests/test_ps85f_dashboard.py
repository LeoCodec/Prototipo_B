from test_ps75_auth import app,PASS
from app.services.authentication_service import bootstrap, now
from app.services.audit_service import init_audit,record
from app.services.technical_dashboard import snapshot,institutional_activity

def test_ps85f_aggregates(app):
    with app.app_context():
        bootstrap('responsable1','Persona ficticia',PASS);init_audit()
        record('institutional.save','POST',200,'127.0.0.1',1,42)
        record('institutional.word','GET',403,'127.0.0.1',1,42)
        record('main.index','GET',302,'127.0.0.1',1)
        record('institutional.save','POST',500,'127.0.0.1',1,42)
        d=snapshot();assert d['total']==4 and d['errors']==1 and d['rejected']==1
        assert d['success_pct']==25.0 and d['error_pct']==25.0
        assert sum(b['n'] for b in d['bins'])==4
        assert d['accounts']==1 and d['free_gib']>=0
        assert institutional_activity()[0]['target_id']==42
        assert institutional_activity()[0]['username']=='responsable1'
