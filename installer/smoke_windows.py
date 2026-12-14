"""Smoke test of the packaged server using only temporary fake data."""
import argparse
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import urllib.request
from urllib.parse import urlsplit

def main():
    p=argparse.ArgumentParser();p.add_argument('--bundle',required=True);a=p.parse_args()
    bundle=Path(a.bundle).resolve();exe=bundle/'server'/'IPPLIAP_Server.exe'
    if not (bundle/'IPPLIAP.exe').is_file() or not exe.is_file():raise SystemExit('Bundle incompleto')
    with tempfile.TemporaryDirectory(prefix='IPPLIAP-Smoke-') as tmp:
        proc=subprocess.Popen([str(exe),'--data-dir',str(Path(tmp)/'data'),'--port','0'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        q=queue.Queue()
        def reader():
            for line in proc.stdout:
                if line.startswith(('READY ','ERROR ')):q.put(line.strip())
            q.put('EXIT')
        threading.Thread(target=reader,daemon=True).start()
        try:
            line=q.get(timeout=90)
            if not line.startswith('READY '):raise RuntimeError(line)
            url=line.split(' ',1)[1]; u=urlsplit(url)
            if u.scheme!='http' or u.hostname!='127.0.0.1':raise RuntimeError('URL no local')
            with urllib.request.urlopen(url,timeout=15) as response:
                page=response.read().decode('utf-8','replace')
                if response.status!=200 or 'IPPLIAP' not in page or 'Crear cuenta responsable' not in page:
                    raise RuntimeError('Asistente o plantilla no disponible')
            print('[OK] Servidor empaquetado, SQLite temporal y pantalla inicial HTTP 200.')
        finally:
            if proc.poll() is None:
                try:proc.stdin.write('STOP\n');proc.stdin.flush();proc.stdin.close()
                except (OSError,ValueError):pass
            try:code=proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait();raise RuntimeError('Cierre controlado no completado')
            if code:raise RuntimeError('Servidor termino con codigo '+str(code))
        print('[OK] Cierre controlado; datos temporales eliminados.')

if __name__=='__main__':main()
