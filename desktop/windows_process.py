"""Start external Windows programs without inherited PyInstaller DLL search paths."""
import os
import sys
from contextlib import contextmanager

@contextmanager
def external_dll_search():
    if os.name != 'nt' or not getattr(sys, 'frozen', False):
        yield
        return
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.SetDllDirectoryW.argtypes = [ctypes.c_wchar_p]
    k.SetDllDirectoryW.restype = ctypes.c_int
    if not k.SetDllDirectoryW(None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not k.SetDllDirectoryW(str(sys._MEIPASS)):
            raise ctypes.WinError(ctypes.get_last_error())
