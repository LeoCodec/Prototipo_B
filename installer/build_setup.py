"""Compile the per-user installer with an existing Inno Setup 6 installation."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--build',required=True);p.add_argument('--iscc');a=p.parse_args()
    if os.name!='nt':raise SystemExit('Compile el instalador en Windows.')
    build=Path(a.build).resolve();bundle=build/'dist'/'IPPLIAP';icon=build/'ippliap.ico';out=build/'setup'
    if not all(x.is_file() for x in (bundle/'IPPLIAP.exe',bundle/'server'/'IPPLIAP_Server.exe',bundle/'tools'/'caddy.exe',bundle/'tools'/'caddy.sha256',bundle/'tools'/'Caddy-LICENSE.txt',bundle/'tools'/'tesseract'/'tesseract.exe',bundle/'tools'/'tesseract'/'tessdata'/'spa.traineddata',icon)):
        raise SystemExit('Primero genere y pruebe PS83.')
    candidates=[a.iscc,shutil.which('ISCC.exe'),str(Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Inno Setup 6'/'ISCC.exe'),str(Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Inno Setup 6'/'ISCC.exe')]
    compiler=next((Path(x).resolve() for x in candidates if x and Path(x).is_file()),None)
    if not compiler:raise SystemExit('No se encontro ISCC.exe; instale Inno Setup 6 o indique --iscc.')
    if out.exists():raise SystemExit('La carpeta setup ya existe; use otra compilacion limpia.')
    out.mkdir()
    subprocess.run([str(compiler),'/DBundleDir='+str(bundle),'/DOutputFolder='+str(out),'/DAppIcon='+str(icon),str(ROOT/'installer/IPPLIAP_Setup.iss')],check=True)
    exe=out/'IPPLIAP_Setup_1.0.4.exe'
    if not exe.is_file():raise SystemExit('El instalador no fue generado.')
    with exe.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
    (out/'SHA256SUMS.txt').write_text(digest+'  '+exe.name+'\n',encoding='utf-8')
    print('[OK]',exe,'| SHA256',digest)

if __name__=='__main__':main()
