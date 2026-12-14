import sys
import os
from desktop.release_guard import release_guard
from desktop.launcher import main

if __name__ == '__main__':
    # PyInstaller windowed bootloader has no standard streams.
    for name in ('stdout', 'stderr'):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    try:
        with release_guard('IPPLIAPDesktopPanelV1') as fresh:
            if not fresh:
                raise RuntimeError('IPPLIAP ya esta abierto en esta sesion de Windows.')
            main()
    except Exception as exc:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk(); r.withdraw()
        messagebox.showerror('IPPLIAP', 'No se pudo abrir el panel. Cierre otras instancias y revise la instalacion. (' + type(exc).__name__ + ')')
        r.destroy()
        raise SystemExit(1)
