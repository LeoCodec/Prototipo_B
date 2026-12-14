"""Named Windows mutex for the installer; no elevation or network changes."""
from contextlib import contextmanager
import os

@contextmanager
def release_guard(name):
    if os.name != 'nt':
        yield True
        return
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    api.CreateMutexW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = api.CreateMutexW(None, False, name)
    error = ctypes.get_last_error()
    if not handle:
        raise OSError(error, 'No se pudo crear el bloqueo de aplicacion')
    try:
        yield error != 183
    finally:
        api.CloseHandle(handle)
