import ctypes, ctypes.wintypes as wt, sys
from PIL import Image
from send import find_windows, user32
gdi32 = ctypes.WinDLL("gdi32")
h = find_windows()[0][0]
r = wt.RECT(); user32.GetWindowRect(h, ctypes.byref(r)); w, hh = r.right-r.left, r.bottom-r.top
for flag in (0, 2):  # 2 = PW_RENDERFULLCONTENT
    hdc = user32.GetWindowDC(h); mdc = gdi32.CreateCompatibleDC(hdc); bmp = gdi32.CreateCompatibleBitmap(hdc, w, hh)
    gdi32.SelectObject(mdc, bmp); ok = user32.PrintWindow(h, mdc, flag)
    buf = ctypes.create_string_buffer(w*hh*4)
    class BIH(ctypes.Structure): _fields_=[("a",wt.DWORD),("w",ctypes.c_long),("h",ctypes.c_long),("p",wt.WORD),("b",wt.WORD),("c",wt.DWORD),("s",wt.DWORD),("x",ctypes.c_long),("y",ctypes.c_long),("u",wt.DWORD),("i",wt.DWORD)]
    bi = BIH(ctypes.sizeof(BIH), w, -hh, 1, 32, 0, 0,0,0,0,0)
    gdi32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)
    img.save(f"{sys.argv[1]}/shot_{flag}.png"); print(flag, ok, w, hh, img.getextrema())
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mdc); user32.ReleaseDC(h, hdc)
