"""Build two onedir executables outside the repository; Windows x64 only."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    if os.name!='nt' or platform.machine().upper() not in ('AMD64','X86_64') or sys.maxsize<=2**32:
        raise SystemExit('Use Python de 64 bits en Windows x64.')
    out=Path(a.output).expanduser().resolve()
    if out.exists() or out==ROOT or ROOT in out.parents or out in ROOT.parents:
        raise SystemExit('Use una carpeta nueva fuera del repositorio.')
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
    for exe in (bundle/'IPPLIAP.exe',bundle/'server'/'IPPLIAP_Server.exe'):
        if not exe.is_file(): raise SystemExit('Ejecutable faltante: '+str(exe))
    size=sum(x.stat().st_size for x in bundle.rglob('*') if x.is_file())/1024**2
    print(f'[OK] {bundle} | {size:.1f} MiB. Ejecute smoke_windows.py antes del instalador.')

if __name__=='__main__':main()
