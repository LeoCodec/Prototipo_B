"""First-run roles, explicit LAN commissioning and certificate pairing (Windows)."""
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from desktop.network import interfaces, validate_lan, private_ip
from desktop.windows_process import external_dll_search

PORT = 8443
MAX_PAIR = 32768
HEX = re.compile(r'[0-9a-fA-F]{64}')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def canonical_url(value):
    u = urlsplit(value)
    if u.scheme != 'https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('', '/'):
        raise ValueError('Se requiere una URL HTTPS privada sin rutas ni credenciales.')
    ip = str(private_ip(u.hostname))
    port = u.port
    if port is None or not 1024 <= port <= 65535:
        raise ValueError('Puerto HTTPS no válido.')
    return f'https://{ip}:{port}/'


def pair_payload(url, cert):
    if not 0 < len(cert) <= 16384:
        raise ValueError('Tamaño de certificado no válido.')
    ssl.PEM_cert_to_DER_cert(cert.decode('ascii'))
    return {'schema': 1, 'url': canonical_url(url), 'root_sha256': sha(cert), 'root_pem': cert.decode('ascii')}


def parse_pair(path, fingerprint):
    raw = Path(path).read_bytes()
    if len(raw) > MAX_PAIR:
        raise ValueError('Archivo de conexión demasiado grande.')
    p = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(p, dict) or set(p) != {'schema','url','root_sha256','root_pem'} or p['schema'] != 1:
        raise ValueError('Archivo de conexión no válido.')
    cert = p['root_pem'].encode('ascii')
    clean = fingerprint.strip().lower()
    if not HEX.fullmatch(clean) or sha(cert) != clean or p['root_sha256'] != clean:
        raise ValueError('La huella SHA-256 no coincide. No se importó el certificado.')
    return pair_payload(p['url'], cert)


def ps_literal(s):
    return "'" + str(s).replace("'", "''") + "'"


def ps_encoded(code):
    return base64.b64encode(code.encode('utf-16le')).decode('ascii')


def powershell():
    return str(Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe')


def ps_run(code, timeout=90):
    if os.name != 'nt':
        raise RuntimeError('La configuración automática requiere Windows.')
    command = [powershell(), '-NoProfile', '-NonInteractive', '-EncodedCommand', ps_encoded(code)]
    with external_dll_search():
        p = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=timeout,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if p.returncode:
        raise RuntimeError('PowerShell no completó la operación. ' + (p.stderr or p.stdout)[-1200:])
    return p.stdout.strip()


def install_root(path, expected):
    # Recheck on disk immediately before Windows imports. Never import a key file.
    if sha(Path(path).read_bytes()) != expected:
        raise ValueError('El certificado cambió antes de importar.')
    code = "$ErrorActionPreference='Stop'; $c=Import-Certificate -FilePath " + ps_literal(path) + " -CertStoreLocation Cert:\\CurrentUser\\Root; if (!$c) { throw 'Importacion no completada' }; $c.Thumbprint"
    ps_run(code)


def check_https(url, cert):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=cert.decode('ascii'))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    with opener.open(canonical_url(url) + 'desktop-auth/login', timeout=8) as response:
        if urlsplit(response.geturl()).netloc != urlsplit(url).netloc or urlsplit(response.geturl()).scheme != 'https' or response.status != 200 or 'IPPLIAP' not in response.read(262144).decode('utf-8', 'replace'):
            raise RuntimeError('El servidor no respondió como IPPLIAP.')


def configure_firewall(ip, allowed, port, caddy):
    # No changing network categories, no public profiles, no blanket firewall disable.
    qip = ps_literal(ip)
    query = "$ErrorActionPreference='Stop'; $a=Get-NetIPAddress -AddressFamily IPv4 -IPAddress " + qip + "; (Get-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex).NetworkCategory.ToString()"
    profile = ps_run(query).splitlines()[-1].strip()
    profile = {'Private':'Private', 'DomainAuthenticated':'Domain'}.get(profile)
    if not profile:
        raise ValueError('La red no tiene perfil privado o de dominio. Solicite autorización; no se modificó el perfil.')
    clients = ','.join(ps_literal(x) for x in sorted(allowed))
    # The elevated script contains only validated IPs, port, fixed name and quoted executable path.
    inner = ("$ErrorActionPreference='Stop'; try { "
             "$old=Get-NetFirewallRule -Name 'IPPLIAP-HTTPS-LAN' -ErrorAction SilentlyContinue; "
             "if($old){$old | Remove-NetFirewallRule -ErrorAction Stop}; "
             "New-NetFirewallRule -Name 'IPPLIAP-HTTPS-LAN' -DisplayName 'IPPLIAP HTTPS LAN' "
             "-Direction Inbound -Action Allow -Protocol TCP -LocalAddress " + qip + " -LocalPort " + str(port) +
             " -RemoteAddress " + clients + " -Program " + ps_literal(caddy) + " -Profile " + profile +
             " -ErrorAction Stop | Out-Null; exit 0 } catch { exit 1 }")
    args = '-NoProfile -NonInteractive -EncodedCommand ' + ps_encoded(inner)
    outer = ("$ErrorActionPreference='Stop'; $p=Start-Process -FilePath " + ps_literal(powershell()) +
             " -ArgumentList " + ps_literal(args) + " -Verb RunAs -Wait -PassThru; if($p.ExitCode -ne 0){throw 'No se creo la regla de firewall'}")
    ps_run(outer, timeout=180)


def bundled_caddy():
    if getattr(sys, 'frozen', False):
        folder = Path(sys.executable).resolve().parent / 'tools'
    else:
        folder = Path(os.environ['LOCALAPPDATA']) / 'IPPLIAP-Tools'
    caddy = folder / 'caddy.exe'
    if not caddy.is_file():
        raise FileNotFoundError('Caddy no está incluido. Use la compilación 1.0.2 completa.')
    digest = sha(caddy.read_bytes())
    manifest = folder / 'caddy.sha256'
    if getattr(sys, 'frozen', False):
        if not manifest.is_file() or manifest.read_text(encoding='ascii').strip().lower() != digest:
            raise ValueError('Caddy no coincide con el hash de la compilación.')
    return caddy, digest


def select_mode(root, storage):
    path = storage.config / 'workstation.json'
    if path.exists():
        mode = read_json(path).get('mode')
        if mode not in ('server','client'):
            raise ValueError('Modo de instalación inválido.')
        return mode
    # An existing 1.0.1 database is never silently converted to client mode.
    existing = storage.database.exists() or (storage.config / 'lan.json').exists()
    text = ('¿Esta computadora será el servidor principal?\n\nSí: responsable / servidor.\nNo: practicante / acceso remoto.\nCancelar: salir.')
    if existing:
        text += '\n\nSe detectó una instalación anterior. Elija Sí para conservar su servidor y datos.'
    choice = messagebox.askyesnocancel('IPPLIAP · Primera configuración', text, parent=root)
    if choice is None:
        return None
    if existing and not choice:
        if not messagebox.askyesno('Conservar datos anteriores', 'Se conservarán los datos del servidor anterior, pero no se abrirán ni se usarán en modo cliente. ¿Continuar?', parent=root):
            return None
    mode = 'server' if choice else 'client'
    write_json(path, {'mode':mode})
    return mode


def configure_server(root, storage):
    try:
        rows = interfaces()
        if not rows:
            raise ValueError('No hay interfaces IPv4 privadas activas.')
        current = storage.config / 'lan.json'
        old = read_json(current) if current.exists() else {}
        default = next((i+1 for i,x in enumerate(rows) if x[1] == old.get('ip')), 1)
        choices = '\n'.join(f'{i+1}. {name} — {ip} ({net})' for i,(name,ip,net) in enumerate(rows))
        n = simpledialog.askinteger('Servidor principal', 'Seleccione la interfaz física de la red autorizada (no VMware ni Hyper-V):\n\n'+choices, initialvalue=default, minvalue=1, maxvalue=len(rows), parent=root)
        if n is None: return
        name, ip, net = rows[n-1]
        old_clients = ', '.join(x for x in old.get('allowed', []) if x != ip)
        value = simpledialog.askstring('Equipos autorizados', f'Servidor: {ip} ({net})\nEscriba las IPv4 de los practicantes separadas por comas. Vacío = solo servidor.', initialvalue=old_clients, parent=root)
        if value is None: return
        requested = [x.strip() for x in value.split(',') if x.strip()]
        ip, allowed, port = validate_lan(ip, requested or [ip], int(old.get('port', PORT)), rows)
        caddy, digest = bundled_caddy()
        if not messagebox.askyesno('Autorizar firewall', f'Interfaz: {name}\nServidor: {ip}:{port}\nIP permitidas: {", ".join(sorted(allowed))}\n\nSe solicitará autorización administrativa de Windows para configurar únicamente este puerto y programa. ¿Continuar?', parent=root): return
        configure_firewall(ip, allowed, port, caddy)
        write_json(current, {'ip':ip,'allowed':sorted(allowed),'port':port,'caddy':str(caddy),'sha256':digest})
        messagebox.showinfo('IPPLIAP', f'Red configurada: https://{ip}:{port}/\nSi es una instalación nueva, encienda primero el modo local y cree la cuenta responsable. Luego detenga el servidor y encienda HTTPS.', parent=root)
    except Exception as exc:
        messagebox.showerror('Configuración LAN', str(exc), parent=root)


def export_connection(root, storage, url):
    try:
        url = canonical_url(url or '')
        ca = storage.config / 'lan-pki/pki/authorities/local/root.crt'
        payload = pair_payload(url, ca.read_bytes())
        check_https(url, ca.read_bytes())
        if messagebox.askyesno('Certificado del servidor', '¿Confiar en el certificado raíz generado por este servidor para el usuario de Windows actual?\n\nSHA-256:\n'+payload['root_sha256']+'\n\nEsto agrega una autoridad raíz de confianza.', parent=root):
            install_root(ca, payload['root_sha256'])
        target = filedialog.asksaveasfilename(parent=root, title='Exportar configuración pública', initialfile='IPPLIAP-Conexion.json', defaultextension='.json', filetypes=[('Configuración IPPLIAP','*.json')])
        if not target: return
        target = Path(target).resolve()
        if target.is_relative_to(storage.root.resolve()):
            raise ValueError('Exporte a una ubicación de transferencia, fuera del almacenamiento privado.')
        write_json(target, payload)
        root.clipboard_clear();root.clipboard_append(payload['root_sha256'])
        messagebox.showinfo('Conexión exportada', 'Archivo público exportado. Comparta su SHA-256 por un canal independiente y autorizado (copiado al portapapeles).\n\n'+payload['root_sha256'], parent=root)
    except Exception as exc:
        messagebox.showerror('Conexión', str(exc), parent=root)


def client_window(root, storage):
    root.title('IPPLIAP Desktop 1.0.2 · Practicante')
    root.geometry('580x460')
    frame = ttk.Frame(root,padding=20); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='IPPLIAP · Acceso institucional',font=('Segoe UI',18,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Esta computadora no ejecuta un servidor. Use su cuenta personal.',wraplength=520).pack(anchor='w',pady=8)
    addr = tk.StringVar(value='Sin conexión configurada')
    path = storage.config / 'client.json'
    def load():
        if path.exists(): return canonical_url(read_json(path)['url'])
        raise ValueError('Primero configure la conexión con el servidor.')
    def refresh():
        try: addr.set(load())
        except Exception: addr.set('Sin conexión configurada')
    def pair():
        try:
            source = filedialog.askopenfilename(parent=root,title='Archivo de conexión entregado por el responsable',filetypes=[('Configuración IPPLIAP','*.json')])
            if not source: return
            pin = simpledialog.askstring('Verificación independiente','Introduzca el SHA-256 que le confirmó el responsable por otro canal:',parent=root)
            if pin is None: return
            payload = parse_pair(source,pin)
            if not messagebox.askyesno('Confirmar servidor', 'Servidor: '+payload['url']+'\n\nConfirme que esta dirección es la que le indicó el responsable. ¿Verificar conexión e importar su autoridad raíz para este usuario?',parent=root): return
            cert = payload['root_pem'].encode('ascii')
            check_https(payload['url'],cert)
            public = storage.config / 'client-root.crt'; public.write_bytes(cert)
            install_root(public,payload['root_sha256'])
            write_json(path,{'url':payload['url'],'root_sha256':payload['root_sha256']});refresh()
            messagebox.showinfo('IPPLIAP','Conexión HTTPS verificada y certificado importado.',parent=root)
        except Exception as exc: messagebox.showerror('Conexión',str(exc),parent=root)
    def open_page(suffix):
        try: webbrowser.open(load()+suffix)
        except Exception as exc: messagebox.showerror('IPPLIAP',str(exc),parent=root)
    ttk.Label(frame,textvariable=addr).pack(anchor='w',pady=6)
    ttk.Button(frame,text='Configurar conexión / cambiar servidor',command=pair).pack(fill='x',pady=5)
    ttk.Button(frame,text='Tengo cuenta — Iniciar sesión',command=lambda:open_page('desktop-auth/login')).pack(fill='x',pady=5)
    ttk.Button(frame,text='Tengo invitación — Activar cuenta',command=lambda:open_page('desktop-invites/activate')).pack(fill='x',pady=5)
    ttk.Button(frame,text='No tengo cuenta ni invitación',command=lambda:messagebox.showinfo('IPPLIAP','Solicite una invitación temporal al responsable. No necesita crear un servidor.',parent=root)).pack(fill='x',pady=5)
    ttk.Button(frame,text='Consultar mi IP para solicitar acceso',command=lambda:messagebox.showinfo('Red local','\n'.join(f'{n}: {ip}' for n,ip,_ in interfaces()),parent=root)).pack(fill='x',pady=5)
    def reset_mode():
        if messagebox.askyesno('Cambiar modo', 'Se conserva toda la información. ¿Volver a elegir el modo al iniciar IPPLIAP?', parent=root):
            (storage.config / 'workstation.json').unlink(missing_ok=True)
            root.destroy()
    ttk.Button(frame,text='Cambiar modo de este equipo',command=reset_mode).pack(fill='x',pady=5)
    refresh()
