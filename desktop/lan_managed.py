"""Optional HTTPS LAN mode, controlled by the same desktop panel as local mode."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from desktop.network import validate_lan, TrustedLAN, caddy_config, validate_hostname, https_url
from desktop.server import configure_environment, validate_app, lifecycle_logger
from desktop.maintenance import maintenance_lock
from desktop.managed_server import RunningServer
from desktop.windows_process import external_dll_search


def load_plan(path, rows=None, *, include_hostname=False):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or set(data) not in ({'ip', 'allowed', 'port', 'caddy', 'sha256'}, {'ip', 'allowed', 'port', 'caddy', 'sha256', 'hostname'}):
        raise ValueError('InvalidLANConfig')
    if (not isinstance(data['ip'], str) or type(data['port']) is not int
            or not isinstance(data['allowed'], list) or not data['allowed']
            or not all(isinstance(x, str) for x in data['allowed'])):
        raise ValueError('InvalidLANConfig')
    validate_hostname(data.get('hostname',''))
    ip, allowed, port = validate_lan(data['ip'], data['allowed'], data['port'], rows)
    caddy = Path(data['caddy'])
    if not caddy.is_absolute() or not caddy.is_file() or caddy.name.lower() != 'caddy.exe':
        raise FileNotFoundError('CaddyMissing')
    if not isinstance(data['sha256'], str) or not re.fullmatch('[0-9a-fA-F]{64}', data['sha256']):
        raise ValueError('InvalidCaddyHash')
    with caddy.open('rb') as f:
        if not secrets.compare_digest(hashlib.file_digest(f, 'sha256').hexdigest(), data['sha256'].lower()):
            raise ValueError('CaddyHashMismatch')
    plan = (ip, allowed, port, caddy.resolve())
    return (*plan, validate_hostname(data.get('hostname',''))) if include_hostname else plan


def lan_config(ip, allowed, port, backend, pki_dir, hostname=''):
    path = Path(pki_dir).as_posix()
    if any(x in path for x in ('"', '\n', '\r', '{', '}')):
        raise ValueError('InvalidPKIPath')
    return caddy_config(ip, allowed, port, backend, hostname).replace(
        '    admin off\n', '    admin off\n    storage file_system "'+path+'"\n'
        '    servers {\n        protocols h1 h2\n    }\n', 1)


def health(url, ca):
    # Never skip TLS verification; no proxy or client credentials are used.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(ca))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    with opener.open(url+'desktop-auth/login', timeout=2) as response:
        return response.status == 200 and 'IPPLIAP' in response.read(256*1024).decode('utf-8', 'replace')


def wait_stop(event):
    try:
        if os.name == "nt":
            import ctypes
            import msvcrt
            from ctypes import wintypes

            fd = sys.stdin.fileno()
            handle = msvcrt.get_osfhandle(fd)
            kernel = ctypes.WinDLL(
                "kernel32", use_last_error=True
            )

            get_type = kernel.GetFileType
            get_type.argtypes = [wintypes.HANDLE]
            get_type.restype = wintypes.DWORD

            if get_type(handle) == 3:
                peek = kernel.PeekNamedPipe
                peek.argtypes = [
                    wintypes.HANDLE,
                    ctypes.c_void_p,
                    wintypes.DWORD,
                    ctypes.c_void_p,
                    ctypes.POINTER(wintypes.DWORD),
                    ctypes.c_void_p,
                ]
                peek.restype = wintypes.BOOL
                pending = b""

                while not event.is_set():
                    available = wintypes.DWORD()

                    if not peek(handle, None, 0, None,
                                ctypes.byref(available), None):
                        return

                    if available.value:
                        chunk = os.read(
                            fd, min(available.value, 4096)
                        )
                        if not chunk:
                            return

                        pending += chunk
                        while b"\n" in pending:
                            line, pending = pending.split(b"\n", 1)
                            if line.strip() == b"STOP":
                                return
                    else:
                        event.wait(0.1)
                return

        for line in sys.stdin:
            if line.strip() == "STOP":
                break
    finally:
        event.set()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir', required=True)
    args=p.parse_args(argv)
    stage='storage'; logger=None
    print('STAGE Abriendo almacenamiento',flush=True)
    stop=threading.Event()
    threading.Thread(target=wait_stop,args=(stop,),daemon=True).start()
    try:
        s=configure_environment(args.data_dir)
        with maintenance_lock(s.root):
            logger=lifecycle_logger(s)
            stage='plan'; print('STAGE Verificando configuracion LAN',flush=True); ip,allowed,port,caddy,hostname=load_plan(s.config/'lan.json', include_hostname=True)
            stage='port'
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                if os.name=='nt': sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                sock.bind((ip,port))
            stage='app'
            print('STAGE Inicializando aplicacion y cuentas',flush=True)
            from app import create_app
            from app.models.user import identity_db
            from app.services.authentication_service import eligible
            app=create_app(); validate_app(app,s)
            with app.app_context(),identity_db() as con:
                if not any(eligible(u) for u in con.execute("SELECT * FROM users WHERE role='responsable'")):
                    raise ValueError('ResponsibleRequired')
            app.config.update(IPPLIAP_LAN_MODE=True,SESSION_COOKIE_SECURE=True)
            token=secrets.token_hex(32)
            app.wsgi_app=TrustedLAN(app.wsgi_app,ip,allowed,port,token,hostname)
            env=os.environ.copy();env['IPPLIAP_PROXY_TOKEN']=token
            pki=s.config/'lan-pki'; pki.mkdir(exist_ok=True)
            ca=pki/'pki'/'authorities'/'local'/'root.crt'
            if not pki.resolve().is_relative_to(s.config.resolve()): raise ValueError('InvalidPKIPath')
            url=https_url(ip,port)
            with RunningServer(app,0) as backend, tempfile.TemporaryDirectory(prefix='lan-',dir=s.config) as tmp:
                cfg=Path(tmp)/'Caddyfile'; cfg.write_text(lan_config(ip,allowed,port,backend.port,pki,hostname),encoding='utf-8')
                cmd=[str(caddy),'validate','--config',str(cfg),'--adapter','caddyfile']
                stage='caddy_validate'
                print('STAGE Validando Caddy',flush=True)
                with external_dll_search():
                    result=subprocess.run(cmd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if result.returncode:
                    diagnostic=result.stdout.decode('utf-8','replace').replace(token,'[REDACTED]')[-4000:]
                    logger.error('Caddy validate: %s',diagnostic)
                    raise RuntimeError('CaddyValidateFailed')
                if stop.is_set(): return 0
                stage='caddy_start'
                print('STAGE Iniciando Caddy HTTPS',flush=True)
                with external_dll_search():
                    proc=subprocess.Popen([str(caddy),'run','--config',str(cfg),'--adapter','caddyfile'],env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                def caddy_diagnostics():
                    for raw in proc.stderr:
                        line=raw.decode('utf-8','replace').replace(token,'[REDACTED]').strip()
                        if line:logger.info('Caddy: %s',line[:1500])
                threading.Thread(target=caddy_diagnostics,daemon=True).start()
                try:
                    stage='tls_health'; print('STAGE Comprobando certificado y HTTPS',flush=True); deadline=time.monotonic()+40
                    while not stop.is_set():
                        if proc.poll() is not None or not backend.thread.is_alive(): raise RuntimeError('ChildExited')
                        try:
                            if ca.is_file() and health(url,ca): break
                        except (OSError,ValueError): pass
                        if time.monotonic()>deadline: raise RuntimeError('TLSHealthTimeout')
                        stop.wait(.5)
                    if stop.is_set(): return 0
                    logger.info('LAN TLS health confirmed; authorized client IPs: %d',len(allowed))
                    if hostname:
                        # IP remains usable even when DNS has not been commissioned.
                        named_url=https_url(hostname,port)
                        try:
                            answers={x[4][0] for x in socket.getaddrinfo(hostname,port,type=socket.SOCK_STREAM)}
                            if answers != {ip}: raise ValueError('DNSMismatch')
                            if not health(named_url,ca): raise ValueError('NamedTLSHealth')
                        except (OSError,ValueError) as exc:
                            logger.warning('DNS alias not verified; using IP: %s',type(exc).__name__)
                        else:
                            url=named_url
                            logger.info('Named LAN TLS health confirmed: %s',hostname)
                    if stop.is_set(): return 0
                    print('READY '+url,flush=True)
                    stage='runtime'
                    while not stop.wait(1):
                        if proc.poll() is not None or not backend.thread.is_alive(): raise RuntimeError('ChildExited')
                        validate_lan(ip,list(allowed),port)
                    # Stop accepting new requests at the proxy; backend context drains active requests.
                finally:
                    if proc.poll() is None: proc.terminate()
                    try: proc.wait(timeout=10)
                    except subprocess.TimeoutExpired: proc.kill();proc.wait()
            logger.info('LAN stopped')
        return 0
    except KeyboardInterrupt: return 0
    except Exception as exc:
        msg=stage+' '+type(exc).__name__
        if logger: logger.error('LAN failure: %s',msg)
        print('ERROR '+msg,flush=True)
        return 1

if __name__=='__main__': raise SystemExit(main())
