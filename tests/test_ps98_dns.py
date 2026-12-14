import pytest
from desktop.network import validate_hostname, validate_lan, caddy_config, TrustedLAN, https_url
from desktop.setup_wizard import canonical_url

HOST='estudios-socioeconomicos.ippliap.internal'
IP='192.168.100.3'
CLIENT='192.168.100.23'

@pytest.mark.parametrize('name',['example.com','x.ippliap.internal.evil.com','x_y.ippliap.internal','x.ippliap.internal:443','x\n.ippliap.internal','-x.ippliap.internal'])
def test_reject_names(name):
    with pytest.raises(ValueError): validate_hostname(name)

def test_names_and_port():
    assert validate_hostname(HOST.upper())==HOST
    assert canonical_url('https://'+HOST+':443/')=='https://'+HOST+'/'
    assert canonical_url('https://'+IP+'/')=='https://'+IP+'/'
    assert canonical_url('https://'+HOST+':8443/')=='https://'+HOST+':8443/'
    assert validate_lan(IP,[CLIENT],443,[('Ethernet',IP,'192.168.100.0/24')])[2]==443
    cfg=caddy_config(IP,{IP,CLIENT},443,8080,HOST)
    assert 'https://'+IP+', https://'+HOST in cfg
    assert 'bind '+IP in cfg and 'tls internal' in cfg and 'remote_ip' in cfg
    assert 'reverse_proxy 127.0.0.1:8080' in cfg

@pytest.mark.parametrize('port',[443,8443])
def test_proxy_hosts(port):
    middleware=TrustedLAN(lambda env,start: (start('200 OK',[]),[b'ok'])[1],IP,{CLIENT},port,'secret',HOST)
    def check(host,remote='127.0.0.1',client=CLIENT,token='secret'):
        status=[]
        middleware({'REMOTE_ADDR':remote,'HTTP_HOST':host,'HTTP_X_IPPLIAP_CLIENT':client,'HTTP_X_IPPLIAP_PROXY':token},lambda s,h:status.append(s))
        return status[0]
    suffix='' if port==443 else ':'+str(port)
    assert check(HOST+suffix)=='200 OK'
    assert check(IP+suffix)=='200 OK'
    assert check('evil.example'+suffix)=='403 Forbidden'
    assert check(HOST+suffix,client='192.168.100.99')=='403 Forbidden'
    assert check(HOST+suffix,token='wrong')=='403 Forbidden'
    assert check(HOST+suffix,remote=CLIENT)=='403 Forbidden'
