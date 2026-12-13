"""Offline encrypted backup, verification and restoration into a NEW folder."""
import argparse
import getpass
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from desktop.maintenance import maintenance_lock
from desktop.storage import desktop_storage

MAGIC = b'IPPLIAP-BACKUP-1\x00'
LIMIT = 128 * 1024 * 1024
AREAS = ('instance', 'uploads', 'exports')
DATABASES = ('instance/prototipado_b.db', 'instance/identity.sqlite3')

def key(password, salt):
    if not 15 <= len(password) <= 128: raise ValueError('Use una frase de respaldo de 15 a 128 caracteres.')
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode('utf-8'))

def safe_name(name):
    p = PurePosixPath(name)
    if '\\' in name or ':' in name or p.is_absolute() or len(p.parts)<2 or p.parts[0] not in AREAS or p.as_posix()!=name:
        raise ValueError('Ruta de respaldo no permitida.')
    if any(x in ('','.','..') or x.endswith(('.', ' ')) or bool(re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]|CONIN\$|CONOUT\$)', x.split('.')[0].rstrip(' '), re.I)) or any(ord(c)<32 or c in '<>"|?*' for c in x) for x in p.parts):
        raise ValueError('Nombre de archivo no permitido.')
    return p

def safe_path(p):
    if p.is_symlink() or getattr(p, 'is_junction', lambda:False)(): raise ValueError('No se permiten enlaces ni junctions.')

def db_bytes(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(':memory:')) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('Base SQLite no integra.')
        data=dst.serialize()
        # SQLite deserialize requires rollback-mode header, even when the
        # backup API already copied all committed WAL pages. See sqlite.org/c3ref/deserialize.html.
        if data[18:20]==b"\x02\x02": data=data[:18]+b"\x01\x01"+data[20:]
        return data

def collect(storage):
    for name in DATABASES:
        if not (storage.root/name).is_file(): raise ValueError('Falta una base de datos requerida.')
    stream=io.BytesIO(); total=0; seen=set()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for area in AREAS:
            safe_path(storage.root/area)
            for base, dirs, files in os.walk(storage.root/area, followlinks=False):
                for name in dirs: safe_path(Path(base)/name)
                for name in sorted(files):
                    path=Path(base)/name; safe_path(path)
                    rel=path.relative_to(storage.root).as_posix(); safe_name(rel)
                    if rel in {d+s for d in DATABASES for s in ('-wal','-shm','-journal')}: continue
                    if not path.is_file() or rel.casefold() in seen: raise ValueError('Archivo no regular o duplicado.')
                    seen.add(rel.casefold()); total+=path.stat().st_size
                    if total>LIMIT or len(seen)>10000: raise ValueError('Respaldo supera el limite de 128 MiB o 10000 archivos.')
                    if rel in DATABASES:
                        wal=Path(str(path)+'-wal')
                        if wal.exists():
                            safe_path(wal)
                            if wal.stat().st_size>LIMIT-total: raise ValueError('WAL demasiado grande.')
                        data=db_bytes(path); total+=len(data)-path.stat().st_size
                    else: data=path.read_bytes()
                    if total>LIMIT or len(data)>LIMIT: raise ValueError('Respaldo demasiado grande.')
                    z.writestr(rel,data)
    return stream.getvalue()

def create_backup(storage, output, password):
    output=Path(output).resolve()
    if output.suffix.lower()!='.ipb' or output.exists(): raise ValueError('Seleccione un archivo .ipb nuevo.')
    if output.is_relative_to(storage.root) and not output.is_relative_to(storage.backups): raise ValueError('Use la carpeta backups o un destino externo.')
    with maintenance_lock(storage.root):
        plain=collect(storage); salt=secrets.token_bytes(16); nonce=secrets.token_bytes(12)
        header=MAGIC+salt+nonce
        encrypted=AESGCM(key(password,salt)).encrypt(nonce,plain,header)
        created=False
        try:
            with output.open('xb') as f:
                created=True; f.write(header+encrypted); f.flush(); os.fsync(f.fileno())
        except BaseException:
            if created: output.unlink(missing_ok=True)
            raise
    return output

def unpack(source,password):
    source=Path(source); n=len(MAGIC)
    if source.stat().st_size>LIMIT+4*1024*1024: raise ValueError('Archivo supera el limite.')
    raw=source.read_bytes()
    if not raw.startswith(MAGIC) or len(raw)<n+44: raise ValueError('Formato de respaldo invalido.')
    header=raw[:n+28]
    plain=AESGCM(key(password,raw[n:n+16])).decrypt(raw[n+16:n+28],raw[n+28:],header)
    with zipfile.ZipFile(io.BytesIO(plain)) as z:
        entries=z.infolist(); total=sum(x.file_size for x in entries); names=set(); result={}
        if total>LIMIT or len(entries)>10000: raise ValueError('Contenido excede el limite.')
        for info in entries:
            name=info.filename; safe_name(name)
            if info.is_dir() or name.casefold() in names or (info.external_attr>>16)&0o170000==0o120000: raise ValueError('Entrada no permitida.')
            names.add(name.casefold()); result[name]=z.read(info)
        if not set(DATABASES)<=result.keys(): raise ValueError('Respaldo incompleto.')
        for name in DATABASES:
            with closing(sqlite3.connect(':memory:')) as con:
                con.deserialize(result[name])
                if con.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('Base corrupta.')
                if name.endswith('identity.sqlite3'):
                    tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    if not {'users','sessions','login_limits','invitations','security_events','case_assignments'}<=tables: raise ValueError('Esquema de identidad incompleto.')
        for name,data in result.items():
            if name.startswith('instance/institutional_forms/') and name.endswith('.json'): json.loads(data)
    return result

def restore_new(source, target, password):
    target=Path(target)
    if not target.is_absolute() or target.exists(): raise ValueError('El destino debe ser absoluto y no existir.')
    target=target.resolve(); code=Path(__file__).resolve().parents[1]
    if target==code or target.is_relative_to(code) or code.is_relative_to(target): raise ValueError('Destino debe estar fuera del codigo.')
    if not target.parent.is_dir(): raise ValueError('La carpeta padre debe existir.')
    content=unpack(source,password)
    stage=Path(tempfile.mkdtemp(prefix='.ippliap-restore-',dir=target.parent))
    try:
        for area in (*AREAS,'backups','config','logs'): (stage/area).mkdir()
        for name,data in content.items():
            p=stage/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
        with closing(sqlite3.connect(stage/DATABASES[1])) as con:
            con.execute('DELETE FROM sessions'); con.execute('DELETE FROM login_limits')
            con.execute('UPDATE invitations SET revoked=1 WHERE redeemed_by IS NULL'); con.commit()
        if target.exists(): raise ValueError('Destino ya existe.')
        stage.rename(target)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return target

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    c=sub.add_parser('create'); c.add_argument('--data-dir',required=True); c.add_argument('--output',required=True)
    v=sub.add_parser('verify'); v.add_argument('--file',required=True)
    r=sub.add_parser('restore'); r.add_argument('--file',required=True); r.add_argument('--target',required=True)
    a=p.parse_args(); pw=getpass.getpass('Frase de respaldo: ')
    try:
        if a.action=='create':
            if pw!=getpass.getpass('Repita la frase: '): raise ValueError('Las frases no coinciden.')
            print('[OK]',create_backup(desktop_storage(a.data_dir),a.output,pw))
        elif a.action=='verify': print('[OK] Respaldo autentico, archivos:',len(unpack(a.file,pw)))
        else: print('[OK] Copia restaurada sin modificar el original:',restore_new(a.file,a.target,pw))
    except Exception as e:
        print('[ERROR]',type(e).__name__, '- revise frase, espacio, integridad o ruta.'); return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
