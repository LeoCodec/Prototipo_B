import hashlib
import json
import sys
import pytest
from desktop.lan_managed import load_plan,lan_config
from desktop import packaging_runtime as r

ROWS=[('Ethernet','192.168.100.3','192.168.100.0/24')]

def test_plan_integrity(tmp_path):
    c=tmp_path/'caddy.exe';c.write_bytes(b'test binary not executed')
    f=tmp_path/'lan.json'; data=dict(ip='192.168.100.3',allowed=['192.168.100.23'],port=8443,caddy=str(c),sha256=hashlib.sha256(c.read_bytes()).hexdigest())
    f.write_text(json.dumps(data))
    assert load_plan(f,ROWS)[1]=={'192.168.100.3','192.168.100.23'}
    c.write_bytes(b'changed')
    with pytest.raises(ValueError,match='CaddyHashMismatch'):load_plan(f,ROWS)
    data['allowed']=['192.168.1.2']; f.write_text(json.dumps(data))
    with pytest.raises(ValueError):load_plan(f,ROWS)

def test_config(tmp_path):
    cfg=lan_config('192.168.100.3',{'192.168.100.23'},8443,12345,tmp_path/'pki')
    assert 'storage file_system "' in cfg and 'protocols h1 h2' in cfg
    assert 'skip_install_trust' in cfg and 'tls internal' in cfg and '127.0.0.1:12345' in cfg
    assert 'remote_ip 192.168.100.23' in cfg and 'respond 403' in cfg

def test_lan_command(monkeypatch,tmp_path):
    monkeypatch.setattr(sys,'frozen',False,raising=False)
    assert r.server_command(tmp_path,lan=True)==[sys.executable,'-m','desktop.lan_managed','--data-dir',str(tmp_path)]
    monkeypatch.setattr(sys,'frozen',True,raising=False)
    monkeypatch.setattr(sys,'executable',str(tmp_path/'IPPLIAP.exe'))
    f=tmp_path/'server'/'IPPLIAP_Server.exe';f.parent.mkdir();f.touch()
    assert r.server_command(tmp_path,lan=True)==[str(f),'--data-dir',str(tmp_path),'--lan']
