from desktop.managed_server import Drain

def test_ps81_drain_rejects_new():
    g=Drain(lambda env,start:[b'ok']);g.drain();result=[]
    assert g({},lambda status,headers:result.append(status))==[]
    assert result==['503 Service Unavailable']

def test_ps81_iterable_releases():
    g=Drain(lambda env,start:[b'ok']);it=g({},lambda *a:None)
    assert g.active==1 and list(it)==[b'ok'] and g.active==0
    it.close();assert g.active==0
