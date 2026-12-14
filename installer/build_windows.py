"""Build two onedir executables outside the repository; Windows x64 only."""
import argparse
import hashlib
import re
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--caddy',required=True);p.add_argument('--caddy-sha256',required=True);p.add_argument('--caddy-license');a=p.parse_args()
    if os.name!='nt' or platform.machine().upper() not in ('AMD64','X86_64') or sys.maxsize<=2**32:
        raise SystemExit('Use Python de 64 bits en Windows x64.')
    out=Path(a.output).expanduser().resolve()
    if out.exists() or out==ROOT or ROOT in out.parents or out in ROOT.parents:
        raise SystemExit('Use una carpeta nueva fuera del repositorio.')
    caddy=Path(a.caddy).resolve(); expected=a.caddy_sha256.lower()
    if caddy.name.lower()!='caddy.exe' or not caddy.is_file() or not re.fullmatch('[0-9a-f]{64}',expected) or hashlib.sha256(caddy.read_bytes()).hexdigest()!=expected:
        raise SystemExit('Caddy faltante o SHA-256 distinto del esperado.')
    license_path=Path(a.caddy_license).resolve() if a.caddy_license else next((x for x in caddy.parent.iterdir() if x.is_file() and x.name.lower() in ('license','license.txt','license.md')),None)
    if not license_path or not license_path.is_file():raise SystemExit('Incluya la licencia de la distribución oficial de Caddy mediante --caddy-license.')
    out.mkdir(parents=True)
    (out/'specs').mkdir()
    logo=ROOT/'app/static/img/ippliap-mark.png'
    icon=out/'ippliap.ico'
    with Image.open(logo) as im:
        im.convert('RGBA').resize((256,256),Image.Resampling.LANCZOS).save(icon,format='ICO',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    common=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--noupx','--paths',str(ROOT),'--icon',str(icon),'--distpath',str(out/'dist'),'--specpath',str(out/'specs')]
    def build(name,entry,extra):
        cmd=common+['--name',name,'--workpath',str(out/'work'/name)]+extra+[str(ROOT/'installer'/entry)]
        subprocess.run(cmd,cwd=ROOT,check=True)
    build('IPPLIAP','panel_entry.py',['--windowed','--add-data',str(logo)+':app/static/img'])
    build('IPPLIAP_Server','server_entry.py',['--console','--add-data',str(ROOT/'app/templates')+':app/templates','--add-data',str(ROOT/'app/static')+':app/static','--collect-data','docx','--hidden-import','sqlalchemy.dialects.sqlite.pysqlite'])
    bundle=out/'dist'/'IPPLIAP'
    shutil.move(str(out/'dist'/'IPPLIAP_Server'),str(bundle/'server'))
    tools=bundle/'tools';tools.mkdir()
    shutil.copy2(caddy,tools/'caddy.exe');shutil.copy2(license_path,tools/'Caddy-LICENSE.txt')
    for notice in caddy.parent.glob('NOTICE*'):
        if notice.is_file():shutil.copy2(notice,tools/notice.name)
    (tools/'caddy.sha256').write_text(expected+'\n',encoding='ascii')
    for exe in (bundle/'IPPLIAP.exe',bundle/'server'/'IPPLIAP_Server.exe'):
        if not exe.is_file(): raise SystemExit('Ejecutable faltante: '+str(exe))
    size=sum(x.stat().st_size for x in bundle.rglob('*') if x.is_file())/1024**2
    print(f'[OK] {bundle} | {size:.1f} MiB. Ejecute smoke_windows.py antes del instalador.')

if __name__=='__main__':main()
