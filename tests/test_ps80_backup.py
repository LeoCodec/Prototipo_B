import sqlite3
from pathlib import Path
from contextlib import closing
import pytest
from cryptography.exceptions import InvalidTag
from desktop.storage import desktop_storage
from desktop.maintenance import maintenance_lock
from desktop.backup import create_backup, unpack, restore_new, safe_name

PW='Frase ficticia para respaldos 82'
@pytest.fixture
def data(tmp_path):
    s=desktop_storage(tmp_path/'data')
    with closing(sqlite3.connect(s.database)) as c:
        c.execute('CREATE TABLE sample (id INTEGER)');c.execute('INSERT INTO sample VALUES(3)');c.commit()
    with closing(sqlite3.connect(s.instance/'identity.sqlite3')) as c:
        for t in ('users','sessions','login_limits','security_events','case_assignments'):
            c.execute(f'CREATE TABLE {t}(id INTEGER)');c.execute(f'INSERT INTO {t} VALUES(1)')
        c.execute('CREATE TABLE invitations(redeemed_by INTEGER, revoked INTEGER)');c.execute('INSERT INTO invitations VALUES(NULL,0)');c.commit()
    (s.instance/'institutional_forms').mkdir();(s.instance/'institutional_forms'/'1.json').write_text('{"sample":true}')
    return s

def test_ps80_roundtrip(data,tmp_path):
    f=create_backup(data,data.backups/'test.ipb',PW)
    assert b'"sample":true' not in f.read_bytes()
    assert 'instance/institutional_forms/1.json' in unpack(f,PW)
    target=restore_new(f,tmp_path/'restored',PW)
    with closing(sqlite3.connect(target/'instance/identity.sqlite3')) as c:
        assert c.execute('SELECT count(*) FROM sessions').fetchone()==(0,)
        assert c.execute('SELECT revoked FROM invitations').fetchone()==(1,)
    with closing(sqlite3.connect(data.instance/'identity.sqlite3')) as c: assert c.execute('SELECT count(*) FROM sessions').fetchone()==(1,)
    with pytest.raises(ValueError): restore_new(f,target,PW)

def test_ps80_wrong_password_and_tampering(data):
    f=create_backup(data,data.backups/'test.ipb',PW)
    with pytest.raises(InvalidTag): unpack(f,'Otra frase falsa bastante larga')
    b=bytearray(f.read_bytes());b[-1]^=1;f.write_bytes(b)
    with pytest.raises(InvalidTag): unpack(f,PW)

def test_ps80_lock(data):
    with maintenance_lock(data.root):
        with pytest.raises(RuntimeError): create_backup(data,data.backups/'locked.ipb',PW)

def test_ps80_paths():
    for name in ('../evil','instance/../evil','/instance/x','instance/CON','uploads/a\\b','exports/x:stream'):
        with pytest.raises(ValueError): safe_name(name)


def test_ps80_wal(data):
    from desktop.backup import db_bytes
    with closing(sqlite3.connect(data.database)) as c:
        c.execute('PRAGMA journal_mode=WAL');c.execute('INSERT INTO sample VALUES(4)');c.commit()
        content=db_bytes(data.database)
        with closing(sqlite3.connect(':memory:')) as copy:
            copy.deserialize(content)
            assert copy.execute('SELECT id FROM sample ORDER BY id').fetchall()==[(3,),(4,)]
