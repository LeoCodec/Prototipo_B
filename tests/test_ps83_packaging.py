import sys
from pathlib import Path
from desktop import packaging_runtime as r

def test_source_command(monkeypatch,tmp_path):
    monkeypatch.setattr(sys,'frozen',False,raising=False)
    assert r.server_command(tmp_path)==[sys.executable,'-m','desktop.managed_server','--data-dir',str(tmp_path)]

def test_frozen_command(monkeypatch,tmp_path):
    monkeypatch.setattr(sys,'frozen',True,raising=False)
    monkeypatch.setattr(sys,'executable',str(tmp_path/'IPPLIAP.exe'))
    p=tmp_path/'server'/'IPPLIAP_Server.exe';p.parent.mkdir();p.touch()
    assert r.server_command(tmp_path/'data')==[str(p),'--data-dir',str(tmp_path/'data')]

def test_data_directory_and_size(monkeypatch,tmp_path):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path));monkeypatch.setattr(sys,'frozen',True,raising=False)
    assert r.data_directory()==tmp_path/'IPPLIAP-Desktop'
    monkeypatch.setattr(sys,'frozen',False,raising=False)
    assert r.data_directory()==tmp_path/'IPPLIAP-Desktop-Prueba'
    (tmp_path/'a').write_bytes(b'abc');assert r.used_bytes(tmp_path)==3
