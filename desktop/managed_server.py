"""Server subprocess for the desktop panel; STOP or pipe EOF drains active requests."""
import argparse
import threading
import sys
from desktop.server import configure_environment, validate_app, lifecycle_logger, port_value
from desktop.maintenance import maintenance_lock

class Drain:
    def __init__(self, app):
        self.app=app; self.cv=threading.Condition(); self.active=0; self.stopping=False
    def __call__(self, environ, start_response):
        with self.cv:
            if self.stopping:
                start_response('503 Service Unavailable',[('Content-Type','text/plain'),('Content-Length','0')]); return []
            self.active+=1
        def release():
            with self.cv:
                self.active-=1; self.cv.notify_all()
        try: iterable=self.app(environ,start_response)
        except BaseException: release(); raise
        return Tracked(iterable,release)
    def drain(self):
        with self.cv:
            self.stopping=True
            while self.active: self.cv.wait()

class Tracked:
    def __init__(self, iterable, release): self.iterable=iterable; self.iterator=iter(iterable); self.release=release; self.closed=False
    def __iter__(self): return self
    def __next__(self):
        try: return next(self.iterator)
        except BaseException: self.close(); raise
    def close(self):
        if not self.closed:
            self.closed=True
            try:
                if hasattr(self.iterable,'close'): self.iterable.close()
            finally: self.release()

class RunningServer:
    def __init__(self, app, port=8080):
        from waitress import create_server
        self.gate=Drain(app)
        self.server=create_server(self.gate,host='127.0.0.1',port=port,threads=4,max_request_body_size=16*1024*1024)
        self.port=self.server.effective_port
        self.thread=threading.Thread(target=self.server.run,daemon=True,name='ippliap-server')
    def __enter__(self): self.thread.start(); return self
    def __exit__(self,*args):
        self.gate.drain()  # do not force-kill while a write is in progress
        self.server.task_dispatcher.shutdown()
        self.server.close()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--data-dir'); p.add_argument('--port',type=port_value,default=8080); a=p.parse_args()
    try:
        s=configure_environment(a.data_dir)
        with maintenance_lock(s.root):
            from app import create_app
            app=create_app();validate_app(app,s);logger=lifecycle_logger(s)
            with RunningServer(app,a.port) as service:
                logger.info('Managed local server started')
                print(f'READY http://127.0.0.1:{service.port}/',flush=True)
                while True:
                    line=sys.stdin.readline()
                    if not line or line.strip()=='STOP': break
            logger.info('Managed local server stopped')
    except KeyboardInterrupt: return 0
    except Exception as e: print('ERROR '+type(e).__name__,flush=True);return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
