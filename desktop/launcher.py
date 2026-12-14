"""IPPLIAP Desktop panel. Run with python -m desktop.launcher until PS83."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import webbrowser
from desktop.backup import create_backup, unpack, restore_new
from desktop.storage import desktop_storage
from desktop.packaging_runtime import data_directory, server_command, logo_path, used_bytes, network_summary
from desktop.panel_icons import load_icons

class Panel:
    def __init__(self,root,storage):
        self.root=root;self.storage=storage;self.process=None;self.url=None;self.events=queue.Queue();self.busy=False;self.closing=False;self.stopping=False;self.last_error=''
        root.title('IPPLIAP Desktop 1.0.1');root.geometry('640x720');root.minsize(550,650);root.configure(bg='#eef2e8');root.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(root);style.configure('TButton',padding=9,font=('Segoe UI',10));style.configure('TLabel',font=('Segoe UI',11));style.configure('Header.TLabel',font=('Segoe UI',20,'bold'),foreground='#36580c');style.configure('Accent.TButton',font=('Segoe UI',12,'bold'))
        frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True);frame.columnconfigure(0,weight=1);frame.columnconfigure(1,weight=1)
        try:
            self.logo=tk.PhotoImage(file=str(logo_path())); root.iconphoto(True,self.logo)
        except (OSError,tk.TclError): self.logo=None
        ttk.Label(frame,text='IPPLIAP Desktop 1.0.1',style='Header.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(frame,text='Gestión institucional · Uso privado').grid(row=1,column=0,columnspan=2,sticky='w',pady=(0,15))
        self.status=tk.StringVar(value='Servidor detenido');self.address=tk.StringVar(value='Acceso compartido deshabilitado')
        ttk.Label(frame,textvariable=self.status,font=('Segoe UI',12,'bold')).grid(row=2,column=0,columnspan=2,sticky='w')
        ttk.Label(frame,textvariable=self.address).grid(row=3,column=0,columnspan=2,sticky='w',pady=(0,8))
        self.start_button=ttk.Button(frame,text='Encender servidor',command=self.start);self.start_button.grid(row=4,column=0,sticky='ew',padx=3,pady=4)
        self.stop_button=ttk.Button(frame,text='Detener servidor',command=self.stop);self.stop_button.grid(row=4,column=1,sticky='ew',padx=3,pady=4)
        self.online=[]
        b=ttk.Button(frame,text='Abrir sistema socioeconómico',style='Accent.TButton',command=lambda:self.open_path(''));b.grid(row=5,column=0,columnspan=2,sticky='ew',pady=6);self.online.append(b)
        routes=[('Administrar usuarios','desktop-admin/users'),('Invitar practicante','desktop-invites/'),('Asignar expedientes','desktop-access/assignments'),('Seguridad institucional','desktop-audit/summary')]
        for i,(title,path) in enumerate(routes):
            b=ttk.Button(frame,text=title,command=lambda p=path:self.open_path(p));b.grid(row=6+i//2,column=i%2,sticky='ew',padx=3,pady=4);self.online.append(b)
        self.offline=[]
        for i,(title,fn) in enumerate([('Crear respaldo cifrado',self.backup),('Verificar respaldo',self.verify),('Restaurar en carpeta nueva',self.restore),('Consultar almacenamiento',self.disk)]):
            b=ttk.Button(frame,text=title,command=fn);b.grid(row=8+i//2,column=i%2,sticky='ew',padx=3,pady=4);self.offline.append(b)
        ttk.Button(frame,text='Ayuda y seguridad',command=self.help).grid(row=10,column=0,columnspan=2,sticky='ew',pady=8)
        ttk.Label(frame,text='Para respaldar, cierre los formularios y detenga el servidor.\nEl acceso de otros equipos se configura por separado.',wraplength=500).grid(row=11,column=0,columnspan=2,sticky='w')
        self.icons=load_icons(root)
        for button,key in zip([self.start_button,self.stop_button,*self.online,*self.offline], ["start","stop","web","users","invite","assign","shield","backup","verify","restore","disk"]):
            button.configure(image=self.icons[key],compound="left")
        ttk.Button(frame,text="Consultar red local",image=self.icons["network"],compound="left",command=self.network_info).grid(row=12,column=0,sticky="ew",padx=3,pady=4)
        self.lan_button=ttk.Button(frame,text='Encender en red (HTTPS)',command=lambda:self.start(lan=True));self.lan_button.grid(row=12,column=1,sticky='ew',padx=3,pady=4)
        self.refresh();root.after(150,self.poll)
    def refresh(self):
        running=self.process is not None
        self.start_button.configure(state='disabled' if running or self.busy else 'normal');self.stop_button.configure(state='normal' if running and not self.stopping else 'disabled')
        self.lan_button.configure(state='disabled' if running or self.busy else 'normal')
        for b in self.online:b.configure(state='normal' if self.url else 'disabled')
        for b in self.offline:b.configure(state='disabled' if running or self.busy else 'normal')
    def start(self,lan=False):
        if self.process or self.busy:return
        if lan:
            if not (self.storage.config/'lan.json').is_file():
                messagebox.showinfo('Red HTTPS','El personal técnico debe configurar los equipos autorizados, Caddy y el firewall primero. El modo local sigue disponible.');return
            if not messagebox.askyesno('Red HTTPS','¿Iniciar acceso compartido en la red privada configurada? Use solo equipos y certificados autorizados.'):return
        self.stopping=False;self.last_error=''
        self.status.set('Iniciando servidor…');self.address.set('Comprobando HTTPS…' if lan else 'Acceso compartido deshabilitado')
        try:
            self.process=subprocess.Popen(server_command(self.storage.root,lan=lan),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError: self.status.set('No se pudo iniciar');return
        proc=self.process
        def reader():
            for line in proc.stdout:
                if line.startswith('READY '): self.events.put(('ready',line.strip().split(' ',1)[1]))
                elif line.startswith('ERROR '): self.events.put(('server_error',line.strip()[6:]))
            self.events.put(('exit',proc.wait()))
        threading.Thread(target=reader,daemon=True).start();self.refresh()
    def stop(self):
        if not self.process or self.stopping:return
        self.stopping=True;self.url=None;self.status.set('Deteniendo: esperando operaciones activas…');self.address.set('No cierre el equipo');self.refresh()
        try:self.process.stdin.write('STOP\n');self.process.stdin.flush();self.process.stdin.close()
        except (OSError,ValueError):pass
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=='ready':
                    if not self.stopping:self.url=value;self.status.set('Servidor activo');self.address.set(value);self.refresh()
                elif kind=='server_error':self.last_error=value
                elif kind=='exit':
                    self.process=None;self.url=None;self.stopping=False;self.status.set('Servidor detenido' if value==0 else 'Error de inicio o del servidor');self.address.set('Acceso compartido deshabilitado');self.refresh()
                    if value!=0 and not self.closing:messagebox.showerror('IPPLIAP','No se pudo mantener el servidor. '+self.last_error+'\nConsulte soporte; puede volver al modo local.')
                    if self.closing:self.root.destroy();return
                else:
                    self.busy=False;self.status.set('Servidor detenido');self.refresh()
                    (messagebox.showinfo if kind=='ok' else messagebox.showerror)('IPPLIAP',value)
        except queue.Empty:pass
        self.root.after(150,self.poll)
    def open_path(self,path):
        if self.url:webbrowser.open(self.url+path)
    def password(self,confirm=False):
        p=simpledialog.askstring('Respaldo','Frase de respaldo (mínimo 15 caracteres):',show='*',parent=self.root)
        if p is None:return None
        if confirm and p!=simpledialog.askstring('Respaldo','Repita la frase:',show='*',parent=self.root):messagebox.showerror('IPPLIAP','Las frases no coinciden.');return None
        return p
    def work(self,fn):
        if self.busy or self.process:return
        self.busy=True;self.status.set('Procesando respaldo…');self.refresh()
        def run():
            try:self.events.put(('ok',fn()))
            except Exception as e:self.events.put(('error','Operación no completada ('+type(e).__name__+'). Revise frase, espacio y ruta.'))
        threading.Thread(target=run,daemon=True).start()
    def backup(self):
        f=filedialog.asksaveasfilename(initialdir=self.storage.backups,initialfile='IPPLIAP-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.ipb',defaultextension='.ipb',filetypes=[('Respaldo cifrado','*.ipb')]);
        if not f:return
        pw=self.password(True)
        if pw is not None:self.work(lambda:'Respaldo creado:\n'+str(create_backup(self.storage,f,pw)))
    def verify(self):
        f=filedialog.askopenfilename(initialdir=self.storage.backups,filetypes=[('Respaldo cifrado','*.ipb')]);
        if not f:return
        pw=self.password()
        if pw is not None:self.work(lambda:f'Respaldo auténtico: {len(unpack(f,pw))} archivos.')
    def restore(self):
        f=filedialog.askopenfilename(initialdir=self.storage.backups,filetypes=[('Respaldo cifrado','*.ipb')]);
        if not f:return
        parent=filedialog.askdirectory(initialdir=self.storage.root.parent,title='Carpeta padre protegida para la copia restaurada');
        if not parent:return
        name='IPPLIAP-Restaurado-'+datetime.now().strftime('%Y%m%d-%H%M%S');target=Path(parent)/name
        pw=self.password()
        if pw is not None:self.work(lambda:'Copia restaurada, original intacto:\n'+str(restore_new(f,target,pw))+'\nNo se activa automáticamente.')
    def disk(self):
        free=shutil.disk_usage(self.storage.root).free/1024**3;used=used_bytes(self.storage.root)/1024**2;messagebox.showinfo('Almacenamiento',f'{self.storage.root}\nUso de IPPLIAP: {used:.2f} MiB\nEspacio disponible: {free:.2f} GiB')
    def network_info(self):
        messagebox.showinfo("Red local",network_summary()+"\n\n"+(self.url if self.url else "Servidor sin dirección activa.")+"\nEl modo HTTPS requiere configuración previa de soporte.")
    def help(self):messagebox.showinfo('Ayuda','Use una cuenta personal. No comparta contraseñas.\nRespalde con el servidor detenido. Guarde la frase aparte.\nEl panel requiere una sesión de Windows autorizada.\nLa red compartida requiere configuración técnica HTTPS.')
    def close(self):
        if self.busy:messagebox.showinfo('IPPLIAP','Espere a que termine el respaldo.');return
        if self.process:
            if not messagebox.askyesno('IPPLIAP','¿Detener el servidor y cerrar el panel?'):return
            self.closing=True;self.stop()
        else:self.root.destroy()

def main():
    p=argparse.ArgumentParser();p.add_argument('--data-dir');a=p.parse_args()
    path=a.data_dir or str(data_directory())
    s=desktop_storage(path);root=tk.Tk();Panel(root,s);root.mainloop()

if __name__=='__main__':main()
