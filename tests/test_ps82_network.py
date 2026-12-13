import pytest
from desktop.network import validate_lan,TrustedLAN,caddy_config
ROWS=[('Ethernet','192.168.100.3','192.168.100.0/24')]

def test_ps82_allowlist():
    ip,allowed,port=validate_lan('192.168.100.3',['192.168.100.23'],8443,ROWS)
    assert allowed=={'192.168.100.3','192.168.100.23'}
    for other in ('8.8.8.8','192.168.1.23','192.168.100.255'):
        with pytest.raises(ValueError):validate_lan(ip,[other],port,ROWS)

def test_ps82_proxy_rejects_forgery():
    captured=[];statuses=[]
    app=TrustedLAN(lambda env,start:captured.append(env) or [b'ok'],'192.168.100.3',{'192.168.100.23'},8443,'secret')
    base={'REMOTE_ADDR':'127.0.0.1','HTTP_HOST':'192.168.100.3:8443','HTTP_X_IPPLIAP_CLIENT':'192.168.100.23','HTTP_X_IPPLIAP_PROXY':'secret'}
    for change in ({'HTTP_X_IPPLIAP_PROXY':'bad'},{'HTTP_X_IPPLIAP_CLIENT':'192.168.100.85'},{'REMOTE_ADDR':'192.168.100.23'},{'HTTP_HOST':'other.local'}):
        assert app(base|change,lambda s,h:statuses.append(s))==[]
    assert statuses==['403 Forbidden']*4 and not captured
    assert app(base,lambda *a:None)==[b'ok']
    assert captured[0]['REMOTE_ADDR']=='192.168.100.23' and captured[0]['wsgi.url_scheme']=='https'
    assert 'HTTP_X_IPPLIAP_PROXY' not in captured[0]

def test_ps82_caddy():
    cfg=caddy_config('192.168.100.3',{'192.168.100.23'},8443,54321)
    for value in ('tls internal','bind 192.168.100.3','remote_ip 192.168.100.23','127.0.0.1:54321','persist_config off','{$IPPLIAP_PROXY_TOKEN}'):
        assert value in cfg
