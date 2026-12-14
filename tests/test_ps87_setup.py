from pathlib import Path
import json
import pytest
from desktop.setup_wizard import canonical_url, parse_pair, ps_literal, write_json

@pytest.mark.parametrize('url',['http://192.168.1.2:8443/','https://127.0.0.1:8443/','https://192.168.1.2:444/','https://example.com:8443/','https://user@192.168.1.2:8443/','https://192.168.1.2:8443/other','https://192.168.1.2:8443/?q=1'])
def test_reject_url(url):
    with pytest.raises(ValueError): canonical_url(url)

def test_private_url():
    assert canonical_url('https://192.168.100.3:8443')=='https://192.168.100.3:8443/'

def test_pair_wrong_pin(tmp_path):
    p=tmp_path/'pair.json'
    write_json(p,{'schema':1,'url':'https://192.168.100.3:8443/','root_sha256':'a'*64,'root_pem':'fake'})
    with pytest.raises(ValueError,match='huella'):parse_pair(p,'b'*64)

def test_quoted_ps():
    assert ps_literal("C:\\Users\\O'Neil\\x") == "'C:\\Users\\O''Neil\\x'"
