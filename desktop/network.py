"""Explicit opt-in LAN pilot through Caddy TLS; never expose Waitress directly."""
import argparse
import hmac
import ipaddress
import os
import re
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
import psutil
from desktop.server import configure_environment, validate_app
from desktop.maintenance import maintenance_lock
from desktop.managed_server import RunningServer

PRIVATE=tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def private_ip(value):
    ip=ipaddress.IPv4Address(value)
    if not any(ip in n for n in PRIVATE): raise ValueError('Solo se admiten IPv4 privadas RFC1918.')
    return ip

def validate_hostname(value):
    # Only institution-controlled DNS or reserved private .internal names.
    if not isinstance(value, str):
        raise ValueError('Nombre DNS no valido.')
    name = value.strip().lower()
    if not name:
        return ''
    labels = name.split('.')
    if len(name)>253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', x) for x in labels):
        raise ValueError('Nombre DNS no valido; use letras, numeros y guiones.')
    if not (name.endswith('.ippliap.internal') or name.endswith('.ippliap.edu.mx')):
        raise ValueError('Use un subdominio autorizado de ippliap.internal o ippliap.edu.mx.')
    return name


def valid_https_port(port):
    return type(port) is int and (port == 443 or 1024 <= port <= 65535)


def https_authority(host, port):
    return host if port == 443 else f'{host}:{port}'


def https_url(host, port):
    return 'https://' + https_authority(host, port) + '/'


def interfaces():
    import socket
    stats=psutil.net_if_stats();rows=[]
    for name,addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:continue
        for addr in addresses:
            if addr.family!=socket.AF_INET or not addr.netmask:continue
            try: ip=private_ip(addr.address);net=ipaddress.IPv4Network(f'{ip}/{addr.netmask}',strict=False)
            except ValueError:continue
            rows.append((name,str(ip),str(net)))
    return rows

def validate_lan(ip, allowed, port, rows=None):
    ip=private_ip(ip)
    if not valid_https_port(port): raise ValueError('Puerto HTTPS: 443 o 1024–65535.')
    matches=[x for x in (interfaces() if rows is None else rows) if x[1]==str(ip)]
    if len(matches)!=1:raise ValueError('Seleccione una IP activa e inequívoca del servidor.')
    net=ipaddress.IPv4Network(matches[0][2]); clients={private_ip(x) for x in allowed}|{ip}
    if len(clients)>32 or any(x not in net or x in (net.network_address,net.broadcast_address) for x in clients):raise ValueError('Las IP autorizadas deben ser de la misma subred (maximo 32 equipos).')
    return str(ip),frozenset(map(str,clients)),port

class TrustedLAN:
    def __init__(self,app,host,allowed,port,token,hostname=''):
        self.app=app;self.host=https_authority(host,port);self.allowed=allowed;self.token=token
        names=[host]+([validate_hostname(hostname)] if hostname else [])
        self.hosts={https_authority(x,port) for x in names}
        if port==443: self.hosts.update(f'{x}:443' for x in names)
    def __call__(self,env,start):
        # Never trust browser-supplied forwarded headers. Only the local proxy
        # knows the ephemeral capability and overwrites the two private headers.
        source=env.get('REMOTE_ADDR','');marker=env.get('HTTP_X_IPPLIAP_PROXY','');ip=env.get('HTTP_X_IPPLIAP_CLIENT','')
        valid=source=='127.0.0.1' and hmac.compare_digest(marker.encode(),self.token.encode()) and ip in self.allowed and env.get('HTTP_HOST','').lower() in self.hosts
        if not valid:
            start('403 Forbidden',[('Content-Type','text/plain; charset=utf-8'),('Cache-Control','no-store'),('Content-Length','0')]);return []
        env=env.copy();env['REMOTE_ADDR']=ip;env['wsgi.url_scheme']='https';env['ippliap.trusted_lan']=True
        env.pop('HTTP_X_IPPLIAP_PROXY',None);env.pop('HTTP_X_IPPLIAP_CLIENT',None)
        return self.app(env,start)

def caddy_config(ip,allowed,port,backend,hostname=''):
    # All interpolated values validated by validate_lan; token injected via env.
    clients=' '.join(sorted(allowed))
    hostname=validate_hostname(hostname)
    addresses=', '.join('https://'+https_authority(x,port) for x in ([ip,hostname] if hostname else [ip]))
    return f'''{{
    admin off
    persist_config off
    auto_https disable_redirects
    skip_install_trust
}}
{addresses} {{
    bind {ip}
    tls internal
    @allowed remote_ip {clients}
    handle @allowed {{
        reverse_proxy 127.0.0.1:{backend} {{
            header_up X-IPPLIAP-Proxy {{$IPPLIAP_PROXY_TOKEN}}
            header_up X-IPPLIAP-Client {{http.request.remote.host}}
        }}
    }}
    handle {{
        respond 403
    }}
}}
'''

def firewall_commands(caddy,ip,allowed,port):
    program="'"+str(caddy).replace("'","''")+"'";remote=','.join("'"+x+"'" for x in sorted(allowed))
    return f"New-NetFirewallRule -DisplayName 'IPPLIAP HTTPS LAN' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress '{ip}' -LocalPort {port} -RemoteAddress {remote} -Program {program} -Profile Private\nRemove-NetFirewallRule -DisplayName 'IPPLIAP HTTPS LAN'"

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['detect','plan','serve']);p.add_argument('--ip');p.add_argument('--allow',action='append',default=[]);p.add_argument('--port',type=int,default=8443);p.add_argument('--caddy');p.add_argument('--data-dir');p.add_argument('--confirm-lan',action='store_true');a=p.parse_args()
    try:
        if a.action=='detect':
            for name,ip,net in interfaces():print(f'{name}: {ip} ({net})')
            return 0
        ip,allowed,port=validate_lan(a.ip,a.allow,a.port)
        if not a.caddy:raise ValueError('Indique la ruta absoluta de caddy.exe.')
        caddy=Path(a.caddy)
        if not caddy.is_absolute() or not caddy.is_file():raise ValueError('No se encontro el ejecutable de Caddy.')
        if a.action=='plan':print(caddy_config(ip,allowed,port,8080));print(firewall_commands(caddy,ip,allowed,port));return 0
        if not a.confirm_lan:raise ValueError('Active --confirm-lan solo en una red autorizada con TLS y firewall revisados.')
        s=configure_environment(a.data_dir)
        with maintenance_lock(s.root):
            from app import create_app
            from app.models.user import identity_db
            app=create_app();validate_app(app,s)
            with app.app_context(),identity_db() as con:
                if not con.execute("SELECT 1 FROM users WHERE role='responsable' AND active=1 LIMIT 1").fetchone():raise ValueError('Cree primero la cuenta responsable en modo local.')
            app.config.update(IPPLIAP_LAN_MODE=True,SESSION_COOKIE_SECURE=True)
            token=secrets.token_hex(32)
            app.wsgi_app=TrustedLAN(app.wsgi_app,ip,allowed,port,token)
            env=os.environ.copy();env['IPPLIAP_PROXY_TOKEN']=token
            with RunningServer(app,0) as backend, tempfile.TemporaryDirectory(prefix='lan-',dir=s.config) as tmp:
                cfg=Path(tmp)/'Caddyfile';cfg.write_text(caddy_config(ip,allowed,port,backend.port),encoding='utf-8')
                subprocess.run([str(caddy),'validate','--config',str(cfg),'--adapter','caddyfile'],env=env,check=True)
                proc=subprocess.Popen([str(caddy),'run','--config',str(cfg),'--adapter','caddyfile'],env=env,stdin=subprocess.DEVNULL)
                try:
                    print(f'[LAN] Iniciando https://{ip}:{port}/. Compruebe el certificado en el navegador. Ctrl+C para detener.',flush=True)
                    # If Caddy exits, stop backend; if IP disappears or interface changes, close both.
                    while proc.poll() is None and backend.thread.is_alive():
                        time.sleep(1)
                        try:validate_lan(ip,allowed,port)
                        except ValueError:break
                    raise RuntimeError("LAN detenida: revise red y procesos.")
                finally:
                    if proc.poll() is None:proc.terminate()
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
        return 0
    except KeyboardInterrupt:return 0
    except Exception as e:print('[ERROR]',type(e).__name__, '- revise configuracion LAN, Caddy y permisos.');return 1

if __name__=='__main__':raise SystemExit(main())
