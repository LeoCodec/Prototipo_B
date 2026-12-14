"""Runtime paths for source and the Windows onedir release."""
import os
from pathlib import Path
import sys


def frozen():
    return bool(getattr(sys, 'frozen', False))


def data_directory():
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise ValueError('LOCALAPPDATA no disponible; indique --data-dir.')
    return Path(base) / ('IPPLIAP-Desktop' if frozen() else 'IPPLIAP-Desktop-Prueba')


def server_command(root, lan=False):
    if frozen():
        path = Path(sys.executable).resolve().parent / 'server' / 'IPPLIAP_Server.exe'
        if not path.is_file():
            raise FileNotFoundError('Servidor de la instalacion no encontrado.')
        return [str(path), '--data-dir', str(root)] + (['--lan'] if lan else [])
    return [sys.executable, '-m', 'desktop.lan_managed' if lan else 'desktop.managed_server', '--data-dir', str(root)]


def logo_path():
    return Path(__file__).resolve().parents[1] / 'app' / 'static' / 'img' / 'ippliap-mark.png'


def used_bytes(root):
    total = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        safe=[]
        for d in dirs:
            p=Path(base)/d
            try:
                if not p.is_symlink() and not getattr(p.lstat(), 'st_file_attributes', 0) & 1024: safe.append(d)
            except OSError: continue
        dirs[:]=safe
        for name in files:
            p = Path(base)/name
            try:
                st = p.lstat()
                if not p.is_symlink() and not getattr(st, 'st_file_attributes', 0) & 1024:
                    total += st.st_size
            except OSError:
                continue
    return total


def network_summary():
    import socket
    import ipaddress
    import psutil
    rows=[]
    stats=psutil.net_if_stats()
    for name, addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup: continue
        for addr in addresses:
            if addr.family!=socket.AF_INET: continue
            ip=ipaddress.IPv4Address(addr.address)
            if any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
                rows.append(f'{name}: {ip}')
    return '\n'.join(rows) or 'No se detectaron IPv4 privadas activas.'
