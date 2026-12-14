"""First-run roles, explicit LAN commissioning and certificate pairing (Windows)."""
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import socket
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from desktop.network import (interfaces, validate_lan, private_ip, validate_hostname,
                             valid_https_port, https_url)
from desktop.windows_process import external_dll_search

PORT = 443
DEFAULT_HOST = "estudios-socioeconomicos.ippliap.internal"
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
    try:
        host = str(private_ip(u.hostname))
    except ValueError:
        host = validate_hostname(u.hostname)
        if not host: raise ValueError('Nombre de servidor no valido.')
    port = 443 if u.port is None else u.port
    if not valid_https_port(port):
        raise ValueError('Puerto HTTPS no válido.')
    return https_url(host,port)


def pair_payload(url, cert, server_ip=None):
    if not 0 < len(cert) <= 16384:
        raise ValueError('Tamaño de certificado no válido.')
    ssl.PEM_cert_to_DER_cert(cert.decode('ascii'))
    payload = {'schema': 1, 'url': canonical_url(url), 'root_sha256': sha(cert), 'root_pem': cert.decode('ascii')}
    if server_ip is not None:
        ip = str(private_ip(server_ip))
        host = urlsplit(payload['url']).hostname
        if host != ip and not validate_hostname(host):
            raise ValueError('Nombre de servidor inválido.')
        payload.update(schema=2, server_ip=ip)
    return payload


def parse_pair(path, fingerprint):
    raw = Path(path).read_bytes()
    if len(raw) > MAX_PAIR:
        raise ValueError('Archivo de conexión demasiado grande.')
    p = json.loads(raw.decode('utf-8-sig'))
    keys = {'schema','url','root_sha256','root_pem'}
    if not isinstance(p, dict) or type(p.get('schema')) is not int or not (
        (p['schema']==1 and set(p)==keys) or
        (p['schema']==2 and set(p)==keys|{'server_ip'})
    ):
        raise ValueError('Archivo de conexión no válido.')
    cert = p['root_pem'].encode('ascii')
    clean = fingerprint.strip().lower()
    if not HEX.fullmatch(clean) or sha(cert) != clean or p['root_sha256'] != clean:
        raise ValueError('La huella SHA-256 no coincide. No se importó el certificado.')
    if p['schema']==2 and not isinstance(p.get('server_ip'), str):
        raise ValueError('Dirección del servidor no válida.')
    return pair_payload(p['url'], cert, p.get('server_ip'))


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
    url = canonical_url(url)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=cert.decode('ascii'))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    with opener.open(canonical_url(url) + 'desktop-auth/login', timeout=8) as response:
        if urlsplit(response.geturl()).netloc != urlsplit(url).netloc or urlsplit(response.geturl()).scheme != 'https' or response.status != 200 or 'IPPLIAP' not in response.read(262144).decode('utf-8', 'replace'):
            raise RuntimeError('El servidor no respondió como IPPLIAP.')


def resolves_only(host, ip):
    try:
        return {x[4][0] for x in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)} == {ip}
    except OSError:
        return False


def same_private_subnet(ip, rows=None):
    address = private_ip(ip)
    for _, own, network in (interfaces() if rows is None else rows):
        net = ipaddress.IPv4Network(network)
        if address in net and address not in (net.network_address, net.broadcast_address):
            return True
    return False


def ensure_local_name(host, ip):
    """One-time, explicit UAC. Preserve unrelated hosts entries; reject conflicts."""
    host = validate_hostname(host)
    ip = str(private_ip(ip))
    if not host or not same_private_subnet(ip):
        raise ValueError('El servidor debe estar en una subred privada conectada.')
    if resolves_only(host, ip): return
    # Inputs are strictly validated above, then quoted. No file path from a peer.
    inner = r"""$ErrorActionPreference='Stop'
$h=Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
$name=__HOST__; $ip=__IP__
$found=$false
foreach($line in [IO.File]::ReadAllLines($h)) {
    $body=($line -split '#',2)[0].Trim()
    if(!$body){continue}
    $parts=$body -split '\s+'
    if($parts.Count -gt 1 -and ($parts[1..($parts.Count-1)] -contains $name)) {
        if($parts[0] -ne $ip){throw 'Existe una entrada diferente para este nombre. Solicite soporte.'}
        $found=$true
    }
}
if(!$found){
    $bytes=[IO.File]::ReadAllBytes($h)
    if($bytes -contains 0){throw 'Codificación del archivo hosts no admitida; solicite soporte'}
    $backup=$h+'.ippliap-'+[Guid]::NewGuid().ToString('N')+'.bak'
    [IO.File]::Copy($h,$backup,$false)
    [IO.File]::AppendAllText($h,"`r`n$ip`t$name`r`n",[Text.Encoding]::ASCII)
}
ipconfig /flushdns | Out-Null
if($LASTEXITCODE -ne 0){throw 'No se pudo limpiar DNS'}
""".replace('__HOST__',ps_literal(host)).replace('__IP__',ps_literal(ip))
    inner = "try {\n"+inner+"\nexit 0 } catch { exit 1 }"
    args = '-NoProfile -NonInteractive -EncodedCommand '+ps_encoded(inner)
    outer = ("$ErrorActionPreference='Stop'; $p=Start-Process -FilePath "+ps_literal(powershell())+
        " -ArgumentList "+ps_literal(args)+" -Verb RunAs -Wait -PassThru; if($p.ExitCode -ne 0){throw 'No se pudo configurar el nombre local; revise conflictos o permisos'}")
    ps_run(outer, timeout=180)
    if not resolves_only(host, ip):
        raise ValueError('El nombre todavía no resuelve exclusivamente a la IP indicada.')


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
        raise FileNotFoundError('Caddy no está incluido. Use la compilación 1.0.4 completa.')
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
        alias = simpledialog.askstring('Nombre institucional (opcional)',
            'Nombre privado sugerido. Vacío = solo IP.\nIPPLIAP configurará este nombre en esta PC con su autorización. Para otros navegadores se necesita DNS o emparejamiento.',
            initialvalue=old.get('hostname') or DEFAULT_HOST, parent=root)
        if alias is None: return
        alias = validate_hostname(alias)
        port = simpledialog.askinteger('Puerto HTTPS', '443 = sin puerto en la URL; 8443 = puerto anterior. Seleccione un puerto libre.',
            initialvalue=int(old.get('port',PORT)) if old.get('hostname') else PORT,minvalue=443,maxvalue=65535,parent=root)
        if port is None: return
        ip, allowed, port = validate_lan(ip, requested or [ip], port, rows)
        caddy, digest = bundled_caddy()
        if not messagebox.askyesno('Autorizar firewall', f'Interfaz: {name}\nServidor: {ip}:{port}\nIP permitidas: {", ".join(sorted(allowed))}\n\nSe solicitará autorización administrativa de Windows para configurar únicamente este puerto y programa. ¿Continuar?', parent=root): return
        if alias and not resolves_only(alias, ip):
            if not messagebox.askyesno('Nombre privado', f'Configurar {alias} → {ip} en esta computadora? Windows solicitará permiso administrativo. Los demás equipos se configuran por separado.', parent=root): return
            ensure_local_name(alias, ip)
        configure_firewall(ip, allowed, port, caddy)
        plan={'ip':ip,'allowed':sorted(allowed),'port':port,'caddy':str(caddy),'sha256':digest}
        if alias: plan['hostname']=alias
        write_json(current, plan)
        messagebox.showinfo('IPPLIAP', f'Red configurada: {https_url(alias or ip,port)}\nIP de respaldo: {https_url(ip,port)}\nEl nombre requiere DNS local. Si es una instalación nueva, cree primero la cuenta responsable en modo local. Luego detenga el servidor y encienda HTTPS.', parent=root)
    except Exception as exc:
        messagebox.showerror('Configuración LAN', str(exc), parent=root)


def export_connection(root, storage, url):
    try:
        url = canonical_url(url or '')
        ca = storage.config / 'lan-pki/pki/authorities/local/root.crt'
        plan = read_json(storage.config / 'lan.json')
        payload = pair_payload(url, ca.read_bytes(), plan['ip'])
        check_https(url, ca.read_bytes())
        if messagebox.askyesno('Certificado del servidor', '¿Confiar en el certificado raíz generado por este servidor para el usuario de Windows actual?\n\nSHA-256:\n'+payload['root_sha256']+'\n\nEsto agrega una autoridad raíz de confianza.', parent=root):
            install_root(ca, payload['root_sha256'])
        target = filedialog.asksaveasfilename(parent=root, title='Exportar configuración pública', initialfile='IPPLIAP-Conexion.json', defaultextension='.json', filetypes=[('Configuración IPPLIAP','*.json')])
        if not target: return
        target = Path(target).resolve()
        if target.is_relative_to(storage.root.resolve()):
            raise ValueError('Exporte a una ubicación de transferencia, fuera del almacenamiento privado.')
        write_json(target, payload)
        # Public CA only; suitable for authorized mobile browser setup.
        mobile = target.parent / ('IPPLIAP-Root-' + payload['root_sha256'][:12] + '.crt')
        if mobile.resolve().is_relative_to(storage.root.resolve()):
            raise ValueError('Seleccione una carpeta de transferencia externa.')
        cert = ca.read_bytes()
        if sha(cert) != payload['root_sha256']:
            raise ValueError('Certificado modificado; exporte nuevamente.')
        try:
            with mobile.open('xb') as stream: stream.write(cert)
        except FileExistsError:
            if mobile.read_bytes() != cert: raise ValueError('Ya existe un certificado diferente con ese nombre.')
        root.clipboard_clear();root.clipboard_append(payload['root_sha256'])
        messagebox.showinfo('Conexión exportada', 'Archivo público exportado. Certificado para móviles: '+str(mobile)+'\nComparta su SHA-256 por un canal independiente y autorizado (copiado al portapapeles).\n\n'+payload['root_sha256'], parent=root)
    except Exception as exc:
        messagebox.showerror('Conexión', str(exc), parent=root)


def offer_server_trust(root, storage, url):
    try:
        ca = storage.config / 'lan-pki/pki/authorities/local/root.crt'
        cert = ca.read_bytes()
        pin = sha(cert)
        marker = storage.config / 'server-trust.json'
        if marker.exists() and read_json(marker).get('root_sha256') == pin: return
        check_https(url, cert)
        if messagebox.askyesno('Certificado de esta computadora', 'IPPLIAP generó una autoridad raíz privada para este servidor. ¿Confiar en ella solo para el usuario actual de Windows?\n\nSHA-256:\n'+pin, parent=root):
            install_root(ca, pin)
            write_json(marker, {'root_sha256':pin})
    except Exception as exc:
        messagebox.showwarning('Certificado', 'No se completó la confianza local: '+str(exc)+'\nPuede usar Exportar conexión y certificado para volver a intentarlo.', parent=root)


def client_window(root, storage):
    root.title('IPPLIAP Desktop 1.0.4 · Practicante')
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
            host = urlsplit(payload['url']).hostname
            ip = payload.get('server_ip')
            if ip:
                if not same_private_subnet(ip):
                    raise ValueError('Conecte el equipo a la misma red privada del servidor.')
                if host != ip:
                    if not messagebox.askyesno('Confirmar dirección privada', f'El responsable debe confirmar esta dirección por separado: {ip} para {host}. ¿Es correcta? Si hace falta, Windows solicitará permisos para resolver el nombre.', parent=root): return
                    ensure_local_name(host, ip)
            check_https(payload['url'],cert)
            public = storage.config / 'client-root.crt'; public.write_bytes(cert)
            install_root(public,payload['root_sha256'])
            write_json(path,{'url':payload['url'],'root_sha256':payload['root_sha256']});refresh()
            messagebox.showinfo('IPPLIAP','Conexión HTTPS verificada y certificado importado.',parent=root)
        except Exception as exc: messagebox.showerror('Conexión',str(exc),parent=root)
    def open_page(suffix):
        try: webbrowser.open(load()+suffix)
        except Exception as exc: messagebox.showerror('IPPLIAP',str(exc),parent=root)
    def action(title, command, help_text):
        row=ttk.Frame(frame); row.pack(fill='x',pady=5)
        ttk.Button(row,text=title,command=command).pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='ⓘ',width=3,command=lambda:messagebox.showinfo(title,help_text,parent=root)).pack(side='right',padx=(4,0))
    ttk.Label(frame,textvariable=addr).pack(anchor='w',pady=6)
    action('Configurar conexión / cambiar servidor', pair, 'Seleccione el archivo JSON entregado por el responsable. Confirme por separado su huella y la dirección del servidor.')
    action('Tengo cuenta — Iniciar sesión', lambda:open_page('desktop-auth/login'), 'Abre el acceso seguro con su cuenta personal.')
    action('Tengo invitación — Activar cuenta', lambda:open_page('desktop-invites/activate'), 'Permite crear su cuenta usando un código temporal del responsable.')
    ttk.Button(frame,text='No tengo cuenta ni invitación',command=lambda:messagebox.showinfo('IPPLIAP','Solicite una invitación temporal al responsable. No necesita crear un servidor.',parent=root)).pack(fill='x',pady=5)
    ttk.Button(frame,text='Consultar mi IP para solicitar acceso',command=lambda:messagebox.showinfo('Red local','\n'.join(f'{n}: {ip}' for n,ip,_ in interfaces()),parent=root)).pack(fill='x',pady=5)
    def reset_mode():
        if messagebox.askyesno('Cambiar modo', 'Se conserva toda la información. ¿Volver a elegir el modo al iniciar IPPLIAP?', parent=root):
            (storage.config / 'workstation.json').unlink(missing_ok=True)
            root.destroy()
    action('Cambiar modo de este equipo', reset_mode, 'Vuelve a elegir servidor o practicante. Conserva los datos existentes.')
    refresh()
    if not path.exists(): root.after_idle(pair)
