import ctypes, ctypes.wintypes as wt
from send import user32, exe_of
@ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, _):
    if user32.IsWindowVisible(h) and exe_of(h).lower().endswith("acadlt.exe"):
        t = ctypes.create_unicode_buffer(512); user32.GetWindowTextW(h, t, 512)
        c = ctypes.create_unicode_buffer(256); user32.GetClassNameW(h, c, 256)
        print(h, repr(t.value), c.value, "owner=", user32.GetWindow(h, 4))
    return True
user32.EnumWindows(cb, 0)
