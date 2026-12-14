import pytest
from desktop.setup_wizard import same_private_subnet, resolves_only, pair_payload, parse_pair, write_json, sha, ensure_local_name
from desktop.context_help import HELP


def test_same_private_subnet():
    rows=[('Ethernet','10.20.1.5','10.20.1.0/24')]
    assert same_private_subnet('10.20.1.6', rows)
    assert not same_private_subnet('10.20.2.6', rows)
    assert not same_private_subnet('10.20.1.255', rows)
    with pytest.raises(ValueError): same_private_subnet('8.8.8.8', rows)


def test_resolution_is_exclusive(monkeypatch):
    import socket
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:[(None,None,None,None,('10.20.1.5',0))])
    assert resolves_only('estudios-socioeconomicos.ippliap.internal','10.20.1.5')
    assert not resolves_only('estudios-socioeconomicos.ippliap.internal','10.20.1.6')


def test_pair_v2_and_legacy(tmp_path):
    # Synthetic PEM: test serialization and pinning, not certificate trust.
    cert=b'-----BEGIN CERTIFICATE-----\nYWJj\n-----END CERTIFICATE-----\n'
    path=tmp_path/'pair.json'
    url='https://estudios-socioeconomicos.ippliap.internal/'
    for ip in (None,'10.20.1.5'):
        payload=pair_payload(url,cert,ip)
        write_json(path,payload)
        assert parse_pair(path,sha(cert))==payload
        with pytest.raises(ValueError): parse_pair(path,'0'*64)
    with pytest.raises(ValueError): pair_payload(url,cert,'8.8.8.8')


def test_hosts_no_elevation_when_resolved(monkeypatch):
    import desktop.setup_wizard as w
    monkeypatch.setattr(w,'same_private_subnet',lambda ip:True)
    monkeypatch.setattr(w,'resolves_only',lambda h,ip:True)
    monkeypatch.setattr(w,'ps_run',lambda *a,**k:pytest.fail('No debe elevar permisos'))
    ensure_local_name('estudios-socioeconomicos.ippliap.internal','10.20.1.5')


def test_context_help():
    assert len(HELP)==18
    assert all(HELP.values())
